#!/usr/bin/env python3
"""Minimal test RTSP server for development."""

import argparse
import logging
import os
import socket
import subprocess
import sys
import tempfile
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_free_port():
    """Get a free port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


def wait_for_api(api_port, timeout=10):
    """Wait for MediaMTX API to be ready."""
    import requests

    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"http://localhost:{api_port}/v3/paths/list", timeout=1)
            if r.status_code == 200:
                return True
        except (requests.RequestException, ConnectionError):
            pass
        time.sleep(0.5)
    return False


def main():
    parser = argparse.ArgumentParser(description="Start test RTSP server")
    parser.add_argument(
        "audio_file", nargs="?", default="tests/data/william_tell_gallop.wav"
    )
    parser.add_argument(
        "--media-port", type=int, help="Media port (auto-assigned if not specified)"
    )
    parser.add_argument(
        "--api-port", type=int, help="API port (auto-assigned if not specified)"
    )
    parser.add_argument("--no-stream", action="store_true", help="Start MediaMTX only")

    args = parser.parse_args()

    # Get ports
    media_port = args.media_port or get_free_port()
    api_port = args.api_port or get_free_port()
    rtsp_url = f"rtsp://localhost:{media_port}/test"

    # Create config
    config_content = f"""
rtspAddress: :{media_port}
rtmp: no
hls: no
webrtc: no
srt: no
rtspTransports: [tcp]
api: yes
apiAddress: :{api_port}
metrics: no
pprof: no
logLevel: info
paths:
  all:
    source: publisher
"""

    config_file = tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False)
    config_file.write(config_content)
    config_file.close()

    try:
        # Start MediaMTX
        logger.info(f"Starting MediaMTX on port {media_port}")
        mediamtx = subprocess.Popen(["mediamtx", config_file.name])

        if not wait_for_api(api_port):
            logger.error("MediaMTX failed to start")
            return 1

        logger.info("MediaMTX started successfully")

        if not args.no_stream:
            # Start FFmpeg stream
            if not os.path.exists(args.audio_file):
                logger.error(f"Audio file {args.audio_file} not found")
                return 1

            logger.info(f"Starting FFmpeg stream from {args.audio_file}")
            ffmpeg = subprocess.Popen(
                [
                    "ffmpeg",
                    "-re",
                    "-stream_loop",
                    "-1",
                    "-i",
                    args.audio_file,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-tune",
                    "zerolatency",
                    "-g",
                    "10",
                    "-f",
                    "rtsp",
                    rtsp_url,
                ]
            )

            time.sleep(2)  # Give FFmpeg time to start
            if ffmpeg.poll() is not None:
                logger.error("FFmpeg failed to start")
                return 1

            logger.info(f"RTSP stream available at: {rtsp_url}")

        print("\nRTSP server running:")
        print(f"  Media: rtsp://localhost:{media_port}")
        print(f"  API: http://localhost:{api_port}")
        if not args.no_stream:
            print(f"  Stream: {rtsp_url}")
        print("\nPress Ctrl+C to stop...")

        # Wait for interrupt
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass

    finally:
        # Cleanup
        logger.info("Stopping RTSP server...")
        if "ffmpeg" in locals():
            ffmpeg.terminate()
            ffmpeg.wait(timeout=5)
        if "mediamtx" in locals():
            mediamtx.terminate()
            mediamtx.wait(timeout=5)
        os.unlink(config_file.name)
        logger.info("RTSP server stopped")


if __name__ == "__main__":
    sys.exit(main())
