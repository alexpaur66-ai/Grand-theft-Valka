"""Optional local player for browsers that restrict opening HTML from disk.

Run python3 serve.py in the complete edition, keep the terminal open and
visit the address it prints. Only the listed game files can be read. Media
range requests let the player jump directly to any part of a movie or song.
"""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit


FILES = {
    'Prague-Drive.html', 'Start.html', 'Drivers-Guide.pdf', 'Prague-Drive.mp4',
    'First-drive.mp4', 'START-HERE.txt', 'THIRD-PARTY-NOTICES.txt',
    'Prague-Drive.en.vtt', 'First-drive.en.vtt',
    'Music/Valka-Radio.jpg', 'Music/liner-notes.txt', 'Music/01-blue-hour-on-kampa.mp3',
    'Music/02-last-tram-home.mp3', 'Music/03-silver-on-the-vltava.mp3',
    'Music/04-radlice-redline.mp3', 'Music/05-prague-drive-film-suite.mp3',
    'Stills/01-Saffron.jpg', 'Stills/02-Vltava.jpg', 'Stills/03-After-hours.jpg',
    'Stills/04-Tram-street.jpg', 'Stills/05-Fotografie.jpg', 'Stills/06-Workshop.jpg',
    'Stills/07-River-duel.jpg', 'Stills/08-Night-drive.jpg', 'Stills/09-Kampa.jpg',
} | {f'Scenes/{n:02d}.mp3' for n in range(1,10)}
TYPES = {'.html': 'text/html; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.vtt':'text/vtt',
         '.jpg': 'image/jpeg', '.mp3': 'audio/mpeg', '.mp4': 'video/mp4', '.pdf': 'application/pdf'}


def segment(header, size):
    """Single inclusive byte range. Fall back to the full file for unknown forms."""
    match = re.fullmatch(r'bytes=([0-9]{0,16})-([0-9]{0,16})', header.strip())
    if not match or not any(match.groups()):
        return None
    first, last = match.groups()
    if not first:
        return max(0, size-int(last)), size-1
    return int(first), min(int(last), size-1) if last else size-1


def player_server(root, port):
    root = root.resolve()
    public = {}
    for name in FILES:
        path = root/name
        if path.is_file() and path.resolve() == path:
            public['/'+name] = path
    public['/'] = public.get('/Start.html') or public['/Prague-Drive.html']

    class Player(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self.respond(False)

        def do_GET(self):
            self.respond(True)

        def respond(self, body):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(403)
                return
            path = public.get(urlsplit(self.path).path)
            if not path or not path.is_file() or path.resolve() != path:
                self.send_error(404)
                return
            size = path.stat().st_size
            bounds = segment(self.headers.get('Range',''), size) if body else None
            start, end = bounds or (0, size-1)
            if start > end:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length','0')
                self.end_headers()
                return
            self.send_response(206 if bounds else 200)
            if bounds:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Type', TYPES[path.suffix])
            self.send_header('Content-Length',str(end-start+1))
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','no-cache')
            self.end_headers()
            if body:
                try:
                    with path.open('rb') as data:
                        data.seek(start)
                        left = end-start+1
                        while left:
                            part = data.read(min(256*1024,left))
                            if not part:
                                break
                            self.wfile.write(part)
                            left -= len(part)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    # Browsers abandon preloads when the listener changes tracks.
                    pass

    return ThreadingHTTPServer(('127.0.0.1', port), Player)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    args=parser.parse_args()
    if not 0<=args.port<=65535:
        parser.error('Choose a port from 0 to 65535.')
    folder=Path(__file__).resolve().parent
    if not (folder/'Prague-Drive.html').is_file():
        parser.error('Extract the complete ZIP and leave serve.py beside Prague-Drive.html.')
    try:
        with player_server(folder, args.port) as server:
            print(f'Open http://127.0.0.1:{server.server_port}/ in your browser. Press Ctrl+C here to stop.',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except OSError as problem:
        parser.error(f'{problem}. Try running this command with --port 0 to select a free port.')
