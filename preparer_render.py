"""Poids du profil interactif Render, récupérés uniquement lors du build."""

import preparer_visage
import preparer_yolo

YOLO = preparer_yolo.DEFAULT
WHISPER = YOLO.with_name("ggml-tiny-q5_1.bin")


def prepare():
    preparer_visage.prepare_recognition()
    preparer_yolo.prepare(YOLO)
    preparer_yolo.prepare_verified(
        WHISPER,
        "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny-q5_1.bin",
        32_152_673,
        "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7",
        "Whisper Tiny multilingue Q5_1 · MIT",
    )


if __name__ == "__main__":
    prepare()
