"""Télécharge une playlist YouTube avec choix de la résolution via yt-dlp."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print(
        "Erreur : le module 'yt-dlp' n'est pas installé.\n"
        "Installez-le avec : pip install yt-dlp",
        file=sys.stderr,
    )
    sys.exit(1)

RESOLUTIONS = {
    "1": ("2160", "4K (2160p)"),
    "2": ("1440", "2K (1440p)"),
    "3": ("1080", "Full HD (1080p)"),
    "4": ("720", "HD (720p)"),
    "5": ("480", "SD (480p)"),
    "6": ("360", "360p"),
    "7": ("best", "Meilleure qualité disponible"),
    "8": ("audio", "Audio uniquement (MP3/M4A)"),
}


def detect_ffmpeg() -> str | None:
    """Retourne le chemin vers ffmpeg (PATH ou imageio-ffmpeg), ou None."""
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    try:
        import imageio_ffmpeg  # type: ignore[import-not-found]

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def detect_js_runtimes() -> dict[str, dict]:
    """Détecte les runtimes JS installés pour résoudre les challenges YouTube."""
    runtimes: dict[str, dict] = {}
    for name in ("deno", "node", "bun"):
        path = shutil.which(name)
        if path:
            runtimes[name] = {"path": path}
    return runtimes


def build_format_selector(resolution: str, has_ffmpeg: bool) -> dict:
    """Construit les options de format yt-dlp selon la résolution et ffmpeg."""
    if resolution == "audio":
        opts: dict = {"format": "bestaudio/best"}
        if has_ffmpeg:
            opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
        return opts

    if resolution == "best":
        if has_ffmpeg:
            return {
                "format": "bestvideo+bestaudio/best",
                "merge_output_format": "mp4",
            }
        return {"format": "best[ext=mp4]/best"}

    height = int(resolution)
    if has_ffmpeg:
        return {
            "format": (
                f"bestvideo[height<={height}]+bestaudio/"
                f"best[height<={height}]/best"
            ),
            "merge_output_format": "mp4",
        }
    return {
        "format": f"best[height<={height}][ext=mp4]/best[height<={height}]/best"
    }


def prompt_inputs() -> tuple[str, str]:
    """Demande l'URL de la playlist et la résolution de manière interactive."""
    url = input("Lien de la playlist YouTube : ").strip()
    if not url:
        print("Aucun lien fourni. Annulation.", file=sys.stderr)
        sys.exit(1)

    print("\nChoisissez la résolution maximale :")
    for key, (_, label) in RESOLUTIONS.items():
        print(f"  {key}. {label}")

    choice = input("Votre choix [3 = 1080p] : ").strip() or "3"
    if choice not in RESOLUTIONS:
        print("Choix invalide. Utilisation de 1080p par défaut.")
        choice = "3"

    return url, RESOLUTIONS[choice][0]


def download_playlist(url: str, resolution: str, output_dir: Path) -> None:
    """Télécharge la playlist YouTube dans le dossier spécifié."""
    ffmpeg_path = detect_ffmpeg()
    has_ffmpeg = ffmpeg_path is not None
    if not has_ffmpeg:
        print(
            "Attention : 'ffmpeg' n'est pas détecté.\n"
            "Sans ffmpeg, YouTube ne fournit des flux combinés (vidéo+audio) qu'en 360p.\n"
            "Pour télécharger en 720p/1080p/4K, installez ffmpeg ou lancez : "
            "pip install imageio-ffmpeg\n"
        )

    js_runtimes = detect_js_runtimes()
    if not js_runtimes:
        print(
            "Attention : aucun runtime JavaScript (node, deno, bun) détecté.\n"
            "Certains formats YouTube risquent d'être indisponibles.\n"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    outtmpl = str(
        output_dir / "%(playlist_title,title)s" / "%(playlist_index)02d - %(title)s.%(ext)s"
    )

    ydl_opts: dict = {
        "outtmpl": outtmpl,
        "ignoreerrors": True,  # Continue même si une vidéo est privée/supprimée
        "noplaylist": False,
        **build_format_selector(resolution, has_ffmpeg),
    }
    if ffmpeg_path:
        ydl_opts["ffmpeg_location"] = ffmpeg_path
    if js_runtimes:
        ydl_opts["js_runtimes"] = js_runtimes
        ydl_opts["remote_components"] = ["ejs:github"]

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Télécharge une playlist YouTube avec choix de la résolution."
    )
    parser.add_argument("-u", "--url", help="Lien de la playlist YouTube")
    parser.add_argument(
        "-r",
        "--resolution",
        choices=["2160", "1440", "1080", "720", "480", "360", "best", "audio"],
        help="Résolution maximale souhaitée (ex: 1080, 720, best, audio)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="downloads",
        help="Dossier de destination (défaut: downloads)",
    )
    args = parser.parse_args()

    if args.url and args.resolution:
        url, resolution = args.url, args.resolution
    else:
        url, resolution = prompt_inputs()

    download_playlist(url, resolution, Path(args.output))


if __name__ == "__main__":
    main()
