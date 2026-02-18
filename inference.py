import os
import sys
import numpy as np
import librosa
import joblib
from tensorflow.keras.models import load_model 
from pathlib import Path


if getattr(sys, 'frozen', False):
    # Running as .exe
    BASE_DIR = sys._MEIPASS
else:
    # Running as script
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ARTIFACTS_PATH = os.path.join(BASE_DIR, "artifacts")


model = load_model(os.path.join(ARTIFACTS_PATH, "emotion_model.h5"))
scaler = joblib.load(os.path.join(ARTIFACTS_PATH, "scaler.pkl"))
label_encoder = joblib.load(os.path.join(ARTIFACTS_PATH, "label_encoder.pkl"))


N_MFCC = 40
SAMPLE_RATE = 22050


def extract_mfcc(file_path):
    signal, sr = librosa.load(file_path, sr=SAMPLE_RATE)
    signal, _ = librosa.effects.trim(signal, top_db=25)

    if np.max(np.abs(signal)) > 0:
        signal = signal / np.max(np.abs(signal))

    mfcc = librosa.feature.mfcc(y=signal, sr=sr, n_mfcc=N_MFCC)
    return np.mean(mfcc, axis=1)


def predict_emotion(file_path):
    mfcc = extract_mfcc(file_path)
    mfcc = mfcc.reshape(1, -1)
    mfcc = scaler.transform(mfcc)

    prediction = model.predict(mfcc, verbose=0)
    idx = np.argmax(prediction)

    return {
        "emotion": label_encoder.inverse_transform([idx])[0],
        "confidence": float(np.max(prediction))
    }
