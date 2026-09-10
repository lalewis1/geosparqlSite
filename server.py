#!/usr/bin/env python3
"""Serve the GeoSPARQL UI and proxy loopback SPARQL endpoints (stdlib only)."""
import argparse
import http.client
import ipaddress
import json
from pathlib import Path
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
MAX_REQUEST = 2 * 1024 * 1024
MAX_RESPONSE = 32 * 1024 * 1024
TOKEN = secrets.token_urlsafe(32)


def is_loopback(host):
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type='application/json'):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def error(self, status, message):
        self.reply(status, json.dumps({'error': message}))

    def trusted_request(self):
        # Reject DNS rebinding and cross-origin access to the local proxy.
        try:
            host = self.headers.get('Host', '')
            parsed = urlsplit('http://' + host)
            if not is_loopback(parsed.hostname or '') or parsed.port != self.server.server_port:
                return False
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + host:
                return False
            return self.headers.get('Sec-Fetch-Site') not in ('cross-site', 'same-site')
        except ValueError:
            return False

    def do_GET(self):
        if not self.trusted_request():
            self.error(403, 'Only same-origin localhost access is allowed.')
            return
        path = urlsplit(self.path).path
        if path == '/__geosparql_proxy__/capabilities':
            self.reply(200, json.dumps({'service': 'geosparql-loopback-proxy', 'version': 1, 'token': TOKEN}))
        elif path in ('/', '/index.html'):
            self.reply(200, (ROOT / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        else:
            self.error(404, 'Not found')

    def do_POST(self):
        if not self.trusted_request() or not secrets.compare_digest(self.headers.get('X-GeoSPARQL-Proxy', ''), TOKEN):
            self.error(403, 'Same-origin proxy token required.')
            return
        if self.path != '/__geosparql_proxy__/query':
            self.error(404, 'Not found')
            return
        connection = None
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_REQUEST:
                self.error(413, 'Request must be between 1 byte and 2 MiB.')
                return
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError('Expected a JSON object.')
            endpoint = data.get('endpoint')
            query = data.get('query')
            accept = data.get('accept')
            if not isinstance(endpoint, str) or not isinstance(query, str):
                raise ValueError('Endpoint and query must be strings.')
            if accept not in ('application/sparql-results+json', 'text/turtle'):
                raise ValueError('Unsupported response format.')
            url = urlsplit(endpoint)
            if url.scheme not in ('http', 'https') or not is_loopback(url.hostname or ''):
                raise ValueError('Only HTTP(S) loopback endpoints are permitted.')
            if url.username is not None or url.password is not None or url.fragment:
                raise ValueError('Endpoint credentials and fragments are not supported.')
            port = url.port or (443 if url.scheme == 'https' else 80)
            if port == self.server.server_port:
                raise ValueError('The proxy cannot target its own port.')
            # Never resolve arbitrary names, follow redirects, or use environment proxies.
            host = '127.0.0.1' if url.hostname == 'localhost' else url.hostname
            client = http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection
            connection = client(host, port, timeout=60)
            from urllib.parse import urlencode
            body = urlencode({'query': query}).encode('utf-8')
            path = url.path or '/'
            if url.query:
                path += '?' + url.query
            connection.request('POST', path, body, {
                'Accept': accept,
                'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
            })
            response = connection.getresponse()
            if 300 <= response.status < 400:
                self.error(502, 'Endpoint redirects are not followed; enter the final endpoint URL.')
                return
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                self.error(502, 'Endpoint response exceeds 32 MiB. Reduce the result limit.')
                return
            self.reply(response.status, body, response.getheader('Content-Type', accept))
        except (ValueError, TypeError) as error:
            self.error(400, str(error))
        except (OSError, http.client.HTTPException) as error:
            self.error(502, f'Could not reach endpoint: {error}')
        finally:
            if connection:
                connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'GeoSPARQL search: http://localhost:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
