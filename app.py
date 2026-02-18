
import sys
import os
import math
import threading
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QWidget, QPushButton, QLabel,
    QFileDialog, QGraphicsDropShadowEffect,
)
from PySide6.QtGui import (
    QPixmap, QPainter, QColor, QFont, QPen,
    QRadialGradient, QPainterPath, QBrush,
)
from PySide6.QtCore import QTimer, Qt, QPointF, QRectF, Signal, QObject


class InferenceWorker(QObject):
    finished = Signal(dict)   

    def __init__(self, fn, *args):
        super().__init__()
        self._fn   = fn
        self._args = args

    def run(self):
        try:
            result = self._fn(*self._args)
        except Exception as exc:
            print(f"[InferenceWorker] Error: {exc}")
            result = {"emotion": "neutral", "confidence": 0.0}
        self.finished.emit(result)

ROOT = Path(__file__).resolve().parent   

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


try:
    from inference import predict_emotion
    HAS_INFERENCE = True
    print("[app] ✓ inference.py loaded successfully")
except Exception as exc:
    import random, traceback
    print(f"[app] ✗ Could not import inference.py — running in DEMO mode.\n  Reason: {exc}")
    traceback.print_exc()
    HAS_INFERENCE = False
    def predict_emotion(path):           # demo stub
        import time; time.sleep(1.5)     # fake latency
        import random
        emotions = ['angry','disgust','fear','happy','neutral','sad','surprise']
        return {'emotion': random.choice(emotions), 'confidence': random.uniform(0.65, 0.99)}

try:
    import sounddevice as sd
    import soundfile as sf
    HAS_AUDIO = True
    print("[app] ✓ sounddevice + soundfile available — recording enabled")
except ImportError:
    HAS_AUDIO = False
    print("[app] ✗ sounddevice/soundfile not found — record button disabled")

EMOTIONS = ['angry', 'disgust', 'fear', 'happy', 'neutral', 'sad', 'surprise']

EMOTION_COLORS = {
    'angry':    '#FF4444',
    'disgust':  '#8BC34A',
    'fear':     '#9C27B0',
    'happy':    '#FFD700',
    'neutral':  '#78909C',
    'sad':      '#2196F3',
    'surprise': '#FF9800',
}


EMOTION_UNICODE = {
    'angry':    '😡',
    'disgust':  '🤢',
    'fear':     '😨',
    'happy':    '😄',
    'neutral':  '😐',
    'sad':      '😢',
    'surprise': '😲',
}

NUM_EMOJIS     = len(EMOTIONS)
WHEEL_RADIUS   = 195
WIN_W, WIN_H   = 660, 720
CX, CY         = WIN_W // 2, 310
TICK_MS        = 16          # ≈60 fps
REC_RATE       = 22050
REC_DURATION   = 4           # seconds

WHEEL_IMAGES   = ROOT / 'wheel_images'
RECORDINGS_DIR = ROOT / 'recordings'


def ease_out_expo(t: float) -> float:
    return 1.0 if t >= 1.0 else 1.0 - math.pow(2.0, -10.0 * t)


def neon_glow(widget, hex_color: str, radius: int = 20):
    fx = QGraphicsDropShadowEffect()
    fx.setBlurRadius(radius)
    fx.setColor(QColor(hex_color))
    fx.setOffset(0, 0)
    widget.setGraphicsEffect(fx)


def make_fallback_pixmap(emotion: str, size: int = 64) -> QPixmap:
    """Painted circle + Unicode emoji — used when a PNG is missing/corrupt."""
    px = QPixmap(size, size)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor(EMOTION_COLORS[emotion])
    p.setBrush(QBrush(col))
    p.setPen(QPen(col.lighter(160), 2))
    p.drawEllipse(2, 2, size - 4, size - 4)
    font = QFont()
    font.setPixelSize(size // 2)
    p.setFont(font)
    p.setPen(Qt.white)
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, EMOTION_UNICODE[emotion])
    p.end()
    return px



class EmojiWheel(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Voice Emotion AI")
        self.setFixedSize(WIN_W, WIN_H)

        self.angle             = 0.0
        self.rotation_speed    = 0.0
        self.is_spinning       = False
        self.is_braking        = False
        self.brake_t           = 0.0
        self.brake_start_angle = 0.0
        self.brake_total_deg   = 0.0
        self.target_angle      = 0.0


        self.predicted_emotion = None
        self.confidence        = 0.0
        self.display_conf      = 0.0  
        self.recording         = False
        self.waveform          = []

        self._build_ui()
        self._load_emojis()

        self._ticker = QTimer()
        self._ticker.setInterval(TICK_MS)
        self._ticker.timeout.connect(self._tick)
        self._ticker.start()


    def _build_ui(self):
       
        self.status_lbl = QLabel("Record or upload audio to begin", self)
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setGeometry(80, CY - 22, WIN_W - 160, 44)
        self.status_lbl.setFont(QFont("Courier New", 10, QFont.Bold))
        self.status_lbl.setStyleSheet("color:#00FFFF; background:transparent;")
        self.status_lbl.setWordWrap(True)
        neon_glow(self.status_lbl, "#00FFFF", 20)

        badge_text = "● LIVE" if HAS_INFERENCE else "● DEMO MODE"
        badge_color = "#4CAF50" if HAS_INFERENCE else "#FF9800"
        self.badge_lbl = QLabel(badge_text, self)
        self.badge_lbl.setGeometry(WIN_W - 110, 12, 100, 22)
        self.badge_lbl.setFont(QFont("Courier New", 8, QFont.Bold))
        self.badge_lbl.setStyleSheet(f"color:{badge_color}; background:transparent;")
        self.badge_lbl.setAlignment(Qt.AlignRight)

        btn_y = WIN_H - 118
        base_style = (
            "QPushButton{{"
            "background:{bg}; color:white;"
            "border:2px solid {br}; border-radius:14px;"
            "font-size:14px; font-weight:bold; letter-spacing:1px;"
            "}}"
            "QPushButton:hover{{background:{hv};}}"
            "QPushButton:pressed{{background:{pr};}}"
            "QPushButton:disabled{{background:#1a1a1a; color:#444; border-color:#333;}}"
        )

        self.record_btn = QPushButton("🎤  RECORD", self)
        self.record_btn.setGeometry(CX - 210, btn_y, 185, 54)
        self.record_btn.setStyleSheet(
            base_style.format(bg="#1a3a1a", br="#4CAF50", hv="#2a5a2a", pr="#0f2010"))
        neon_glow(self.record_btn, "#4CAF50", 22)
        self.record_btn.clicked.connect(self._on_record)
        if not HAS_AUDIO:
            self.record_btn.setEnabled(False)
            self.record_btn.setToolTip("Install sounddevice and soundfile to enable recording")

        self.upload_btn = QPushButton("📁  UPLOAD", self)
        self.upload_btn.setGeometry(CX + 25, btn_y, 185, 54)
        self.upload_btn.setStyleSheet(
            base_style.format(bg="#1a2a3a", br="#2196F3", hv="#1a3a5a", pr="#101828"))
        neon_glow(self.upload_btn, "#2196F3", 22)
        self.upload_btn.clicked.connect(self._on_upload)

        self.info_lbl = QLabel("", self)
        self.info_lbl.setAlignment(Qt.AlignCenter)
        self.info_lbl.setGeometry(40, WIN_H - 50, WIN_W - 80, 22)
        self.info_lbl.setFont(QFont("Courier New", 8))
        self.info_lbl.setStyleSheet("color:#444; background:transparent;")

    def _load_emojis(self):
        self.pixmaps = []
        print(f"\n[app] Loading wheel images from: {WHEEL_IMAGES}")
        print(f"[app] Folder exists: {WHEEL_IMAGES.exists()}")

        for emotion in EMOTIONS:
            png = WHEEL_IMAGES / f"{emotion}.png"
            px = None

            if png.exists():
                raw = QPixmap(str(png))
                if not raw.isNull():
                    px = raw.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    print(f"  ✓  {emotion}.png  ({raw.width()}×{raw.height()}px)")
                else:
                    print(f"  ✗  {emotion}.png  — file exists but QPixmap returned null "
                          f"(possibly corrupt PNG or missing Qt image plugin)")
            else:
                print(f"  ✗  {emotion}.png  — NOT FOUND at {png}")

            if px is None:
                px = make_fallback_pixmap(emotion)
                print(f"       → using painted fallback for '{emotion}'")

            self.pixmaps.append(px)

        print()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self._draw_bg(p)
        self._draw_glow_ring(p)
        self._draw_confidence_arc(p)
        self._draw_emojis(p)
        self._draw_hub(p)
        self._draw_waveform(p)
        self._draw_pointer(p)
        p.end()

    def _draw_bg(self, p):
        grad = QRadialGradient(CX, CY, WIN_W * 0.75)
        grad.setColorAt(0, QColor("#1a1a2e"))
        grad.setColorAt(1, QColor("#050508"))
        p.fillRect(self.rect(), QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 7), 1))
        for x in range(0, WIN_W, 40):
            p.drawLine(x, 0, x, WIN_H)
        for y in range(0, WIN_H, 40):
            p.drawLine(0, y, WIN_W, y)

    def _draw_glow_ring(self, p):
        for r, a in [(WHEEL_RADIUS+46, 15), (WHEEL_RADIUS+34, 28),
                     (WHEEL_RADIUS+22, 50), (WHEEL_RADIUS+12, 85)]:
            p.setPen(QPen(QColor(0, 255, 255, a), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(CX, CY), float(r), float(r))
        p.setPen(QPen(QColor("#00FFFF"), 1.5))
        p.drawEllipse(QPointF(CX, CY), float(WHEEL_RADIUS+10), float(WHEEL_RADIUS+10))

    def _draw_confidence_arc(self, p):
        if self.display_conf <= 0.002:
            return
        r   = WHEEL_RADIUS + 58
        rect = QRectF(CX-r, CY-r, 2*r, 2*r)

        p.setPen(QPen(QColor(255, 255, 255, 18), 7, Qt.SolidLine, Qt.RoundCap))

        col = QColor(EMOTION_COLORS.get(self.predicted_emotion, '#00FFFF'))
        p.setPen(QPen(col, 7, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 90*16, -int(self.display_conf * 360 * 16))

        p.setPen(QPen(col))
        p.setFont(QFont("Courier New", 9, QFont.Bold))
        p.drawText(QRectF(CX-50, CY+WHEEL_RADIUS+70, 100, 20),
                   Qt.AlignCenter, f"{self.display_conf*100:.1f}%")

    def _draw_emojis(self, p):
        top_rad = -math.pi / 2  

        for i, pix in enumerate(self.pixmaps):
            theta = 2*math.pi * i/NUM_EMOJIS + math.radians(self.angle)
            ex = CX + WHEEL_RADIUS * math.cos(theta)
            ey = CY + WHEEL_RADIUS * math.sin(theta)


            diff      = abs(((theta - top_rad + math.pi) % (2*math.pi)) - math.pi)
            proximity = max(0.0, 1.0 - diff / (math.pi / 3))  
            scale     = 1.0 + 0.45 * proximity

            emotion      = EMOTIONS[i]
            is_predicted = (emotion == self.predicted_emotion and not self.is_spinning
                            and not self.is_braking)


            if proximity > 0.25 or is_predicted:
                intensity = max(proximity, float(is_predicted))
                gc = QColor(EMOTION_COLORS[emotion])
                for gr, ga in [(58, 40), (42, 80), (26, 140)]:
                    gc.setAlpha(int(ga * intensity))
                    p.setPen(QPen(gc, 1))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(QPointF(ex, ey), float(gr), float(gr))

            sz  = int(64 * scale)
            spx = pix.scaled(sz, sz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(int(ex - sz/2), int(ey - sz/2), spx)


            if proximity > 0.28:
                p.setPen(QColor(255, 255, 255, int(255 * proximity)))
                p.setFont(QFont("Courier New", 8, QFont.Bold))
                p.drawText(QRectF(ex-42, ey+sz/2+3, 84, 16),
                           Qt.AlignCenter, emotion.upper())

    def _draw_hub(self, p):
        r    = WHEEL_RADIUS - 72
        grad = QRadialGradient(CX, CY, r)
        grad.setColorAt(0,   QColor("#0d1b2a"))
        grad.setColorAt(0.7, QColor("#0a1520"))
        grad.setColorAt(1,   QColor("#070e16"))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(0, 180, 255, 50), 1))
        p.drawEllipse(QPointF(CX, CY), float(r), float(r))

    def _draw_waveform(self, p):
        if not self.waveform:
            return
        wave_h = 28
        wave_w = WHEEL_RADIUS - 78
        n = len(self.waveform)
        p.setPen(QPen(QColor(0, 255, 150, 175), 1.5))
        for i in range(n - 1):
            x1 = CX - wave_w + 2*wave_w*i/(n-1)
            x2 = CX - wave_w + 2*wave_w*(i+1)/(n-1)
            y1 = CY + self.waveform[i]   * wave_h
            y2 = CY + self.waveform[i+1] * wave_h
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def _draw_pointer(self, p):

        tip_x = CX
        tip_y = CY - WHEEL_RADIUS - 10
        path  = QPainterPath()
        path.moveTo(tip_x,      tip_y + 26) 
        path.lineTo(tip_x - 11, tip_y + 8)
        path.lineTo(tip_x + 11, tip_y + 8)
        path.closeSubpath()
        p.setBrush(QColor("#00FFFF"))
        p.setPen(Qt.NoPen)
        p.drawPath(path)

        p.setBrush(QColor(0, 255, 255, 60))
        p.drawEllipse(QPointF(tip_x, tip_y + 26), 14.0, 14.0)

    def _tick(self):
        dirty = False

        if self.is_spinning and not self.is_braking:
            self.angle = (self.angle + self.rotation_speed) % 360
            dirty = True

        elif self.is_braking:
            self.brake_t = min(1.0, self.brake_t + TICK_MS / 2400.0)
            eased        = ease_out_expo(self.brake_t)
            self.angle   = (self.brake_start_angle + eased * self.brake_total_deg) % 360
            dirty        = True
            if self.brake_t >= 1.0:
                self.is_braking  = False
                self.is_spinning = False
                self.angle       = self.target_angle % 360
                self._on_stopped()

        if abs(self.display_conf - self.confidence) > 0.001:
            self.display_conf += (self.confidence - self.display_conf) * 0.055
            dirty = True

        if self.recording:
            self.waveform = [math.sin(i*0.42 + self.angle*0.05)*0.5 for i in range(60)]
            dirty = True
        elif self.waveform:
            self.waveform = [v * 0.84 for v in self.waveform]
            if max(abs(v) for v in self.waveform) < 0.01:
                self.waveform = []
            dirty = True

        if dirty:
            self.update()

    def _start_spin(self, speed=8.5):
        self.is_spinning       = True
        self.is_braking        = False
        self.rotation_speed    = speed
        self.predicted_emotion = None
        self.confidence        = 0.0
        self.display_conf      = 0.0
        self.status_lbl.setText("Analysing…")

    def _brake_to(self, emotion: str, confidence: float):
        if emotion not in EMOTIONS:
            emotion = EMOTIONS[0]
        idx = EMOTIONS.index(emotion)

        emoji_base_angle  = 360.0 * idx / NUM_EMOJIS
        desired_wheel_ang = (270.0 - emoji_base_angle) % 360.0

        current = self.angle % 360.0
        extra   = (desired_wheel_ang - current) % 360.0
        if extra < 30:
            extra += 360
        extra += 720  

        self.brake_start_angle = current
        self.brake_total_deg   = extra
        self.target_angle      = (current + extra) % 360.0
        self.brake_t           = 0.0
        self.is_braking        = True
        self.predicted_emotion = emotion
        self.confidence        = confidence

    def _on_stopped(self):
        pct = self.display_conf * 100
        em  = (self.predicted_emotion or "unknown").upper()
        self.status_lbl.setText(f"Predicted Emotion: {em}  ({pct:.1f}%)")
        self.info_lbl.setText("Ready — record or upload another sample")
        self._set_btns(True)

    def _set_btns(self, enabled: bool):
        self.upload_btn.setEnabled(enabled)
        if HAS_AUDIO:
            self.record_btn.setEnabled(enabled)

    def _on_record(self):
        self._set_btns(False)
        self._start_spin(speed=9.5)
        self.recording = True
        self.status_lbl.setText("Recording  (4 s)…")

        RECORDINGS_DIR.mkdir(exist_ok=True)
        rec_path = str(RECORDINGS_DIR / "temp_record.wav")

        def _record_and_infer():
            audio = sd.rec(int(REC_DURATION * REC_RATE), samplerate=REC_RATE, channels=1)
            sd.wait()
            sf.write(rec_path, audio, REC_RATE)
            return predict_emotion(rec_path)

        self._run_worker(_record_and_infer)

    def _on_upload(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select audio file", str(ROOT),
            "Audio Files (*.wav *.mp3 *.flac *.ogg *.m4a)"
        )
        if not path:
            return
        self._set_btns(False)
        self._start_spin(speed=8.0)
        self.info_lbl.setText(f"File: {Path(path).name}")
        self._run_worker(predict_emotion, path)

    def _run_worker(self, fn, *args):
        """Spin up a background thread; use a Qt Signal to safely call _finish on done."""
        worker = InferenceWorker(fn, *args)
        worker.finished.connect(self._finish)   

        self._active_worker = worker

        t = threading.Thread(target=worker.run, daemon=True)
        t.start()

    def _finish(self, result: dict):
        self.recording = False
        self._brake_to(
            result.get('emotion', 'neutral'),
            float(result.get('confidence', 0.0)),
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    from PySide6.QtGui import QPalette
    pal = app.palette()
    pal.setColor(QPalette.Window,          QColor("#121212"))
    pal.setColor(QPalette.WindowText,      QColor("#FFFFFF"))
    pal.setColor(QPalette.Base,            QColor("#1e1e1e"))
    pal.setColor(QPalette.AlternateBase,   QColor("#2a2a2a"))
    pal.setColor(QPalette.Button,          QColor("#2a2a2a"))
    pal.setColor(QPalette.ButtonText,      QColor("#FFFFFF"))
    pal.setColor(QPalette.Highlight,       QColor("#00FFFF"))
    pal.setColor(QPalette.HighlightedText, QColor("#000000"))
    app.setPalette(pal)

    window = EmojiWheel()
    window.show()
    sys.exit(app.exec())