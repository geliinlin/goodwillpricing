"""Start a fresh loopback database and a private mail catcher for screenshots."""
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
import json
import os
from pathlib import Path
import re
import secrets
import socket
import socketserver
import ssl
import subprocess
import sys
import tempfile
from threading import Thread
import time

import mysql.connector

E2E = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(E2E))
from mariadb_fixture import MIGRATIONS, ORDER, seed


def port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


@contextmanager
def database(directory, binaries):
    schema = 'gw_screenshot_test_' + secrets.token_hex(6)
    password = secrets.token_urlsafe(24)
    data = directory / 'db'
    sock = directory / 'mysql.sock'
    settings = [
        '--no-defaults', f'--datadir={data}', '--mysqlx=OFF',
        f'--socket={sock}', f'--log-error={directory / "mysql.log"}',
    ]
    server = binaries / 'mysqld'
    subprocess.run([server, *settings, '--initialize-insecure'], check=True)
    db_port = port()
    process = subprocess.Popen([
        server, *settings, '--bind-address=127.0.0.1', f'--port={db_port}',
        f'--pid-file={directory / "mysql.pid"}',
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        client = [binaries / 'mysql', '--no-defaults', '--user=root', f'--socket={sock}']
        for _ in range(100):
            probe = subprocess.run([*client, '-e', 'SELECT 1'], capture_output=True)
            if not probe.returncode:
                break
            if process.poll() is not None:
                raise RuntimeError((directory / 'mysql.log').read_text().splitlines()[-1])
            time.sleep(.2)
        else:
            raise RuntimeError('The disposable MySQL server did not start.')
        bootstrap = (
            f'CREATE DATABASE `{schema}`;'
            f"CREATE USER 'gw_capture'@'127.0.0.1' IDENTIFIED BY '{password}';"
            f"GRANT ALL ON `{schema}`.* TO 'gw_capture'@'127.0.0.1';"
        )
        subprocess.run(client, input=bootstrap, text=True, check=True)
        migrations = [E2E / 'workflow_base.sql.in', *(MIGRATIONS / name for name in ORDER)]
        for source in migrations:
            subprocess.run([*client, schema], input=source.read_bytes(), check=True,
                           stdout=subprocess.DEVNULL)
        config = dict(host='127.0.0.1', port=db_port, user='gw_capture', password=password,
                      database=schema, connection_timeout=4)
        with mysql.connector.connect(**config) as conn:
            seed(conn, (directory / 'login-password').read_text())
        # 010 is an opt-in historical branch backfill. The fixture's original
        # decision is seeded with its branch snapshot already populated.
        brand_migration = MIGRATIONS / '009_brand_tier_item_type.sql'
        subprocess.run([*client, schema], input=brand_migration.read_bytes(), check=True,
                       stdout=subprocess.DEVNULL)
        with mysql.connector.connect(**config) as conn, conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO USER_ACCOUNT
                    (User_Id,User_First_Name,User_Last_Name,User_Username,User_Email,
                     User_Password_Hash,User_Is_Active,User_Type)
                SELECT 5,'Demo','Limited Admin','limited_e2e','limited_e2e@example.invalid',
                       User_Password_Hash,1,User_Type FROM USER_ACCOUNT WHERE User_Id=1
            """)
            cursor.execute('INSERT INTO ADMINISTRATOR VALUES (5)')
            cursor.execute('INSERT INTO USER_MODULE_ACCESS VALUES (1,1,1,NOW())')
            cursor.execute("""
                INSERT INTO USER_ACCOUNT
                    (User_Id,User_First_Name,User_Last_Name,User_Username,User_Email,
                     User_Password_Hash,User_Is_Active,User_Type)
                SELECT 6,'Demo','First Login','first_e2e','first_e2e@example.invalid',
                       User_Password_Hash,1,User_Type FROM USER_ACCOUNT WHERE User_Id=2
            """)
            cursor.execute('INSERT INTO STORE_STAFF VALUES (6,1)')
            cursor.execute('''INSERT INTO USER_PASSWORD_STATE
                (User_Id,Must_Change_Password,Temp_Password_Expires_At)
                VALUES (6,1,UTC_TIMESTAMP()+INTERVAL 1 DAY)''')
            cursor.execute("""
                INSERT INTO BRAND (Brand_Id,Item_Type_Id,Brand_Name,Brand_Description)
                SELECT 100 + t.Item_Type_Id,t.Item_Type_Id,'Generic','Standard brand tier'
                FROM ITEM_TYPE t
                WHERE NOT EXISTS (
                    SELECT 1 FROM BRAND b
                    WHERE b.Item_Type_Id=t.Item_Type_Id AND b.Brand_Name='Generic'
                )
            """)
            conn.commit()
        yield config
    finally:
        process.terminate()
        process.wait(timeout=30)


class MailHandler(socketserver.StreamRequestHandler):
    """Accept the SMTP commands emitted by the application's smtplib client."""

    def handle(self):
        self.connection.settimeout(10)
        self.wfile.write(b'220 localhost fixture\r\n')
        while line := self.rfile.readline():
            verb = line.split(maxsplit=1)[0].upper()
            response = b'250 OK'
            if verb == b'EHLO':
                response = b'250-localhost\r\n250 AUTH PLAIN'
            elif verb == b'AUTH':
                response = b'235 Authentication successful'
            elif verb == b'DATA':
                self.wfile.write(b'354 End data with a dot\r\n')
                lines = []
                while data := self.rfile.readline():
                    if data == b'.\r\n':
                        break
                    lines.append(data)
                message = BytesParser(policy=policy.default).parsebytes(b''.join(lines))
                recipient = str(message['To'])
                match = re.search(r'[?&]reset_token=([A-Za-z0-9_-]+)', message.get_content())
                if recipient.endswith('@example.invalid') and match:
                    entry = self.server.mail / recipient
                    entry.write_text(match[1])
            elif verb == b'QUIT':
                self.wfile.write(b'221 Closing\r\n')
                return
            self.wfile.write(response + b'\r\n')


@contextmanager
def mail_catcher(directory):
    cert, key = directory / 'mail.crt', directory / 'mail.key'
    config = directory / 'openssl.cnf'
    config.write_text('[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n'
                      '[dn]\nCN=localhost\n[ext]\nsubjectAltName=IP:127.0.0.1\n')
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                    '-config', config, '-keyout', key, '-out', cert],
                   check=True, capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)

    class Server(socketserver.ThreadingTCPServer):
        def get_request(self):
            conn, addr = super().get_request()
            conn.settimeout(10)
            try:
                return context.wrap_socket(conn, server_side=True), addr
            except OSError:
                conn.close()
                raise

    with Server(('127.0.0.1', 0), MailHandler) as server:
        server.mail = directory / 'mail'
        server.mail.mkdir(mode=0o700)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield {
                'EMAIL_SMTP_HOST': '127.0.0.1', 'EMAIL_SMTP_PORT': str(server.server_address[1]),
                'EMAIL_SMTP_USER': 'fixture', 'EMAIL_SMTP_PASSWORD': secrets.token_urlsafe(16),
                'EMAIL_FROM_ADDRESS': 'capture@example.invalid', 'EMAIL_SMTP_SECURITY': 'ssl',
                'SSL_CERT_FILE': str(cert),
            }
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def fixture(binaries):
    with tempfile.TemporaryDirectory(prefix='gws-', dir='/private/tmp' if sys.platform == 'darwin' else '/tmp') as tmp:
        directory = Path(tmp)
        (directory / 'login-password').write_text(secrets.token_urlsafe(18))
        with database(directory, binaries) as config, mail_catcher(directory) as mail:
            private = directory / '.streamlit'
            private.mkdir(mode=0o700)
            settings = private / 'secrets.toml'
            settings.write_text('[mysql]\n' + ''.join(f'{k} = {json.dumps(v)}\n' for k, v in config.items()))
            settings.chmod(0o600)
            yield directory, mail
