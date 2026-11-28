#!/usr/bin/env python3
"""Opt-in Windows desktop-to-TV picture casting over a private LAN.

The GUI captures nothing until Start is clicked. --pattern sends generated
frames instead of desktop contents. No audio, remote input, or cloud service.
Requires Python 3.10+, Pillow, and optionally the project's adb to open the TV.
"""
from __future__ import annotations

import argparse
import datetime
import http.server
import io
import ipaddress
import json
from pathlib import Path
import queue
import secrets
import socket
import subprocess
import threading
import time

from PIL import Image, ImageDraw, ImageGrab

ROOT = Path(__file__).resolve().parents[1]
ADB = ROOT / '.toolchain/sdk/platform-tools/adb.exe'


def private_ipv4(value: str) -> str:
    address = ipaddress.IPv4Address(value.strip())
    if not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast:
        raise ValueError('TV address must be a private LAN IPv4 address')
    return str(address)


class CastSession:
    def __init__(self, target: str, *, pattern: bool = False, port: int = 9866,
                 fps: int = 6, width: int = 1280):
        self.target = private_ipv4(target)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((self.target, 5555))
            self.host = route.getsockname()[0]
        self.pattern = pattern
        self.fps = max(1, min(fps, 15))
        self.width = max(640, min(width, 1920))
        self.token = secrets.token_urlsafe(24)
        self.path = '/lantern-cast/' + self.token
        self.stop_event = threading.Event()
        self.frame_ready = threading.Condition()
        self.frame = b''
        self.sequence = 0
        self.frames_sent = 0
        self.viewer_requests = 0
        self.capture_error = ''
        self.capture_thread = None
        session = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def setup(self):
                super().setup()
                self.connection.settimeout(8)

            def log_message(self, *args):
                pass  # Never log capability URLs or desktop contents.

            def do_GET(self):
                if session.stop_event.is_set():
                    self.send_error(503)
                    return
                if self.client_address[0] not in (session.target, session.host):
                    self.send_error(403)
                    return
                expected_host = session.host + ':' + str(session.server.server_port)
                if self.headers.get('Host') != expected_host:
                    self.send_error(403)
                    return
                if self.path == session.path + '/watch':
                    self.watch()
                elif self.path == session.path + '/stream':
                    self.stream()
                elif self.path == session.path + '/health':
                    self.send_response(204)
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Connection', 'close')
                    self.close_connection = True
                    self.end_headers()
                else:
                    self.send_error(404)

            def watch(self):
                session.viewer_requests += 1
                title = 'Lantern LAN cast - picture only'
                html = ('<!doctype html><html><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width,initial-scale=1">'
                        '<meta name="referrer" content="no-referrer">'
                        '<title>' + title + '</title><style>'
                        'html,body{margin:0;width:100%;height:100%;background:#000;overflow:hidden}'
                        'img{display:block;width:100%;height:100%;object-fit:contain}'
                        '#ended{display:none;position:fixed;top:38%;left:10%;right:10%;text-align:center;'
                        'padding:30px;background:#1b2831;color:#f2f7fa;font:30px sans-serif}'
                        '</style></head><body><img id="picture" alt="Waiting for PC picture" src="' +
                        session.path + '/stream"><div id="ended">投屏已停止或连接已断开<br>按遥控器返回退出</div>'
                        '<script nonce="' + session.token + '">var lost=0;'
                        'function check(){var x=new XMLHttpRequest();'
                        'function fail(){if(++lost>=2){document.getElementById("ended").style.display="block";'
                        'document.getElementById("picture").style.opacity="0.25";}}'
                        'x.open("GET","' + session.path + '/health");x.timeout=1800;'
                        'x.onload=function(){if(x.status===204){lost=0;'
                        'document.getElementById("ended").style.display="none";'
                        'document.getElementById("picture").style.opacity="1";}else fail();};'
                        'x.onerror=fail;x.ontimeout=fail;x.send();}'
                        'setInterval(check,2000);</script></body></html>').encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(html)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Content-Security-Policy', "default-src 'none'; img-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'nonce-" + session.token + "'; frame-ancestors 'none'")
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                self.wfile.write(html)

            def stream(self):
                self.send_response(200)
                self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=lanternframe')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Connection', 'close')
                self.end_headers()
                self.close_connection = True
                previous = -1
                try:
                    while not session.stop_event.is_set():
                        with session.frame_ready:
                            session.frame_ready.wait_for(
                                lambda: session.sequence != previous or session.stop_event.is_set(), timeout=3)
                            frame, sequence = session.frame, session.sequence
                        if not frame or sequence == previous:
                            continue
                        header = ('--lanternframe\r\nContent-Type: image/jpeg\r\nContent-Length: ' +
                                  str(len(frame)) + '\r\n\r\n').encode('ascii')
                        self.wfile.write(header + frame + b'\r\n')
                        self.wfile.flush()
                        session.frames_sent += 1
                        previous = sequence
                except (ConnectionError, OSError):
                    pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True
            request_queue_size = 4

            def handle_error(self, request, client_address):
                pass

            def verify_request(self, request, client_address):
                return client_address[0] in (session.target, session.host)

        # Bind only the adapter that routes to this TV, not every interface.
        self.server = Server((self.host, port), Handler)
        self.url = 'http://' + self.host + ':' + str(self.server.server_port) + self.path + '/watch'

    def start(self):
        self.capture_thread = threading.Thread(target=self.capture, daemon=True)
        self.server_thread = threading.Thread(target=self.server.serve_forever,
                                              kwargs={'poll_interval': 0.2}, daemon=True)
        self.capture_thread.start()
        self.server_thread.start()

    def capture(self):
        try:
            while not self.stop_event.is_set():
                started = time.monotonic()
                if self.pattern:
                    image = Image.new('RGB', (1280, 720), '#10171d')
                    draw = ImageDraw.Draw(image)
                    draw.rectangle((0, 0, 1280, 16), fill='#5ee0bc')
                    draw.text((70, 95), 'LANTERN / LAN CAST TEST', fill='#f2f7fa', font_size=52)
                    draw.text((70, 185), 'PC -> TV | wired LAN | generated image', fill='#a7b6c1', font_size=30)
                    draw.text((70, 270), datetime.datetime.now().strftime('%H:%M:%S'),
                              fill='#5ee0bc', font_size=86)
                    draw.text((70, 420), 'Frame ' + str(self.sequence + 1), fill='white', font_size=34)
                    x = 70 + (self.sequence * 15) % 1020
                    draw.rectangle((x, 530, x + 90, 600), fill='#5ee0bc')
                    draw.text((70, 655), 'Picture only - no desktop captured - no audio',
                              fill='#a7b6c1', font_size=22)
                else:
                    # Primary monitor only; no microphone, sound, or input access.
                    image = ImageGrab.grab(all_screens=False).convert('RGB')
                image.thumbnail((self.width, round(self.width * 9 / 16)), Image.Resampling.BILINEAR)
                encoded = io.BytesIO()
                image.save(encoded, format='JPEG', quality=65)
                with self.frame_ready:
                    self.frame = encoded.getvalue()
                    self.sequence += 1
                    self.frame_ready.notify_all()
                self.stop_event.wait(max(0, 1 / self.fps - (time.monotonic() - started)))
        except Exception as error:
            self.capture_error = type(error).__name__
            self.stop_event.set()
            with self.frame_ready:
                self.frame_ready.notify_all()

    def open_tv(self) -> bool:
        if not ADB.exists():
            return False
        device = self.target + ':5555'
        try:
            r = subprocess.run([str(ADB), 'connect', device], capture_output=True, timeout=8)
            if r.returncode or self.stop_event.is_set():
                return False
            r = subprocess.run([str(ADB), '-s', device, 'shell', 'am', 'start', '-W',
                                '-n', 'com.lantern.tvbrowser/.MainActivity',
                                '-a', 'android.intent.action.VIEW', '-d', self.url,
                                '--ez', 'lantern.cast', 'true'],
                               capture_output=True, timeout=15)
            return r.returncode == 0 and b'Error:' not in r.stdout
        except (OSError, subprocess.TimeoutExpired):
            return False

    def close(self):
        self.stop_event.set()
        with self.frame_ready:
            self.frame_ready.notify_all()
        self.server.shutdown()
        self.server.server_close()
        if self.capture_thread:
            self.capture_thread.join(timeout=3)


def run_gui(target: str):
    import tkinter as tk
    from tkinter import ttk, messagebox
    window = tk.Tk()
    window.title('Lantern - PC to TV')
    window.geometry('700x430')
    window.minsize(650, 400)
    frame = ttk.Frame(window, padding=24)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='电脑画面 → TV', font=('Microsoft YaHei UI', 20, 'bold')).pack(anchor='w')
    ttk.Label(frame, text='同一局域网，有线网卡也可使用。此兼容模式只传画面，不传声音。',
              wraplength=640).pack(anchor='w', pady=(12, 16))
    ttk.Label(frame, text='投影仪 IP').pack(anchor='w')
    target_value = tk.StringVar(value=target)
    address = ttk.Entry(frame, textvariable=target_value, width=30)
    address.pack(anchor='w', pady=(6, 16))
    state = tk.StringVar(value='未分享。点击“开始分享主屏幕”后才会读取桌面；结束请点停止。')
    ttk.Label(frame, textvariable=state, wraplength=640).pack(anchor='w', pady=(0, 12))
    url_value = tk.StringVar()
    url_entry = ttk.Entry(frame, textvariable=url_value, state='readonly')
    url_entry.pack(fill='x', pady=(0, 16))
    buttons = ttk.Frame(frame)
    buttons.pack(anchor='w')
    session = None
    notifications = queue.Queue()

    def stop():
        nonlocal session
        current, session = session, None
        if current:
            current.close()
        state.set('已停止分享；发送服务已关闭。')
        url_value.set('')
        start_button.configure(state='normal')
        stop_button.configure(state='disabled')
        address.configure(state='normal')

    def start():
        nonlocal session
        try:
            session = CastSession(target_value.get())
            session.start()
        except Exception as error:
            messagebox.showerror('无法启动', '请检查投影仪 IP、局域网和 9866 端口。\n' + type(error).__name__)
            return
        current = session
        url_value.set(current.url)
        state.set('正在分享主屏幕。正在尝试打开投影仪浏览器；也可在 TV 手动输入下方地址。')
        start_button.configure(state='disabled')
        stop_button.configure(state='normal')
        address.configure(state='disabled')
        def open_receiver():
            opened = current.open_tv()
            notifications.put((current, opened))
        threading.Thread(target=open_receiver, daemon=True).start()

    start_button = ttk.Button(buttons, text='开始分享主屏幕', command=start)
    start_button.pack(side='left')
    stop_button = ttk.Button(buttons, text='停止分享', command=stop, state='disabled')
    stop_button.pack(side='left', padx=12)
    ttk.Label(frame, text='只允许所填 TV 和本机读取。投屏时保持此窗口开启，结束后可关闭；无需其他电脑中转。',
              wraplength=640).pack(anchor='w', pady=(20, 0))

    def monitor():
        while not notifications.empty():
            current, opened = notifications.get_nowait()
            if session is current:
                state.set('正在分享主屏幕。TV 接收页已打开；按遥控器返回退出投屏。' if opened else
                          '正在分享主屏幕。请在 TV 浏览器输入下方地址。若系统提示防火墙，只允许可信局域网。')
        if session and session.capture_error:
            error = session.capture_error
            stop()
            messagebox.showerror('桌面读取失败', '分享已停止：' + error)
        window.after(500, monitor)

    def quit_window():
        stop()
        window.destroy()

    window.protocol('WM_DELETE_WINDOW', quit_window)
    window.after(500, monitor)
    window.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    # Require callers to provide the destination. A device-specific address
    # must never be baked into a public build or copied to another LAN.
    parser.add_argument('--tv', required=True, help='TV/projector private LAN IPv4 address')
    parser.add_argument('--pattern', action='store_true', help='send generated test frames, never capture the desktop')
    parser.add_argument('--share-screen', action='store_true', help='explicitly share primary screen in command-line mode')
    parser.add_argument('--duration', type=int, default=30)
    parser.add_argument('--open-tv', action='store_true')
    parser.add_argument('--port', type=int, default=9866)
    args = parser.parse_args()
    if not args.pattern and not args.share_screen:
        run_gui(args.tv)
        return
    session = CastSession(args.tv, pattern=args.pattern, port=args.port)
    try:
        session.start()
        opened = session.open_tv() if args.open_tv else False
        print(json.dumps({'mode': 'test-pattern' if args.pattern else 'desktop',
                          'host': session.host, 'port': session.server.server_port,
                          'tv_opened': opened, 'duration': args.duration}), flush=True)
        session.stop_event.wait(max(1, min(args.duration, 7200)))
    finally:
        session.close()
    result = {'mode': 'test-pattern' if args.pattern else 'desktop',
              'frames_produced': session.sequence, 'frames_sent': session.frames_sent,
              'viewer_requests': session.viewer_requests, 'capture_error': session.capture_error,
              'server_stopped': True}
    output = ROOT / 'build/device-checks/pc-cast-result.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result), flush=True)
    if session.capture_error or not session.viewer_requests or not session.frames_sent:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
