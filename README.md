# VoiceEmotionAI

VoiceEmotionAI is a desktop application that analyzes human voice recordings and predicts the underlying emotional state using deep learning.  
The project combines audio signal processing, neural networks, and an interactive desktop UI to deliver real-time emotion recognition from speech.

---

## Overview

Understanding emotions from voice has applications in human–computer interaction, mental health, gaming, customer service, and accessibility tools.  
VoiceEmotionAI was built to explore these ideas through a complete end-to-end system:

- Audio preprocessing  
- Feature extraction (MFCCs)  
- Deep learning–based emotion classification  
- Desktop application with live recording and file upload  

---

## Features

- Record voice directly from the microphone  
- Upload audio files for emotion analysis  
- Predict emotions with confidence scores  
- Interactive desktop UI with animated emotion wheel  
- Trained on multiple emotional speech datasets  
- Exported as a standalone Windows executable  

---

## Supported Emotions

- Angry  
- Disgust  
- Fear  
- Happy  
- Neutral  
- Sad  
- Surprise  

---

## Tech Stack

### Programming Language
- Python 3.11

### Machine Learning
- TensorFlow / Keras  
- Scikit-learn  
- NumPy  

### Audio Processing
- Librosa  
- SoundDevice  
- SoundFile  

### Desktop UI
- PySide6 (Qt for Python)

### Packaging
- PyInstaller (Windows executable)

---

## Project Structure

voice_emotion_ai/
│
├── app.py # Main desktop application
├── inference.py # Model inference logic
├── artifacts/
│ ├── emotion_model.h5 # Trained neural network
│ ├── scaler.pkl # Feature scaler
│ └── label_encoder.pkl # Emotion label encoder
│
├── recordings/ # Temporary recordings
├── notebooks/ # Training and experiments
├── dist/ # Built executable (after PyInstaller)
├── icon.ico # Application icon
└── README.md


---

## Model Training

The model was trained using emotional speech datasets, including:

- Actor-based emotional speech recordings  
- Male and female speakers  
- Multiple emotions with balanced preprocessing  

### Feature Extraction

- Audio resampled to 22,050 Hz  
- Silence trimming and normalization  
- 40 Mel-Frequency Cepstral Coefficients (MFCCs)  
- Mean aggregation across time  

### Model

- Fully connected neural network  
- Softmax output for multi-class emotion classification  
- Accuracy achieved during evaluation: approximately 90% on validation data  

---

## Running the Application (Development)

1. Clone the repository:
git clone https://github.com/wissem-ben-khalifa/VoiceEmotionAI.git

cd VoiceEmotionAI

2. Install dependencies:  pip install -r requirements.txt

3. Run the app:  python app.py


---

## Windows Executable

A standalone Windows executable can be generated using PyInstaller.

Example command: 
pyinstaller --onefile --windowed --icon icon.ico --add-data "artifacts;artifacts" --hidden-import PySide6 --hidden-import PySide6.QtCore --hidden-import PySide6.QtGui --hidden-import PySide6.QtWidgets app.py


The final executable will be available in the `dist/` folder.

---

## Known Limitations

- Emotion recognition accuracy depends heavily on audio quality  
- Background noise can affect predictions  
- Model performance varies across accents and speaking styles  
- Real-time microphone input depends on system audio configuration  

---

## Future Improvements

- Add real-time waveform visualization  
- Improve robustness to background noise  
- Support additional languages  
- Train with larger and more diverse datasets  
- Add macOS and Linux builds  
- Integrate continuous real-time prediction  

---

## Motivation

This project was built as a practical exploration of applied machine learning, combining model training, inference optimization, UI design, and software deployment into a single complete system.

---

## License

This project is released under the MIT License.

---

## Author

Developed by **wissem ben khalifa**  
Feel free to connect or contribute.


