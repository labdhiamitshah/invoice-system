"""Read every sample invoice with PaddleOCR.

python ocr.py         straighten the page first -> results/straightened/
python ocr.py --raw   no clean-up               -> results/raw/

Each invoice gives a .json (text, confidence, box) and a .png with the boxes drawn.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
LOW_CONFIDENCE = 0.95


def load_ocr(straighten=True):
    from paddleocr import PaddleOCR  # slow to import, so only when a page needs reading

    return PaddleOCR(
        engine="onnxruntime",  # same accuracy as Paddle's own engine here, faster, and far smaller to install
        use_doc_orientation_classify=straighten,  # fixes sideways and upside-down pages
        use_doc_unwarping=False,  # tried on the samples: no better
        use_textline_orientation=False,
        # Find text on a page shrunk to 960 px; reading it still uses full detail. Without this, a phone photo
        # took 11 GB of memory and 37 seconds. With it, under 2 GB and 4 seconds, and no less accurate on the samples.
        text_det_limit_type="max",
        text_det_limit_side_len=960,
        text_recognition_batch_size=1,
    )


def read(ocr, source):
    """Return the image OCR actually read, and its lines of text. Source is a file path or a BGR array."""
    page = ocr.predict(source)[0]
    image = Image.fromarray(page["doc_preprocessor_res"]["output_img"][:, :, ::-1])  # BGR to RGB
    lines = [
        {"text": text, "confidence": round(float(score), 3), "box": box.tolist(), "corners": corners.tolist()}
        for text, score, box, corners in zip(page["rec_texts"], page["rec_scores"], page["rec_boxes"], page["rec_polys"])
    ]
    return image, lines


def draw(image, lines):
    pen, font = ImageDraw.Draw(image), ImageFont.load_default(12)
    for line in lines:
        colour = "#d9480f" if line["confidence"] < LOW_CONFIDENCE else "#1f3fd6"
        left, top, right, _ = line["box"]
        pen.rectangle(line["box"], outline=colour, width=2)
        pen.text((right + 4, top), f"{line['confidence']:.0%}", fill=colour, font=font)
    return image


if __name__ == "__main__":
    raw = "--raw" in sys.argv
    out = HERE / "results" / ("raw" if raw else "straightened")
    out.mkdir(parents=True, exist_ok=True)
    ocr = load_ocr(straighten=not raw)
    for path in sorted((HERE / "samples").rglob("*.png")):
        image, lines = read(ocr, str(path))
        (out / f"{path.stem}.json").write_text(json.dumps(lines, indent=2, ensure_ascii=False))
        draw(image, lines).save(out / f"{path.stem}.png")
        print(f"{path.stem}: {len(lines)} pieces of text")
