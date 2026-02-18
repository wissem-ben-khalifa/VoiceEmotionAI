from inference import predict_emotion


test_file = r"C:\Users\user\Documents\project\voice_emotion_ai\end_test_upload\angry.wav"

result = predict_emotion(test_file)
print(result)
