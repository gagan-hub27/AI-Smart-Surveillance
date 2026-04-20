import face_recognition
import os
import numpy as np
import cv2

# 🔥 GLOBAL STORAGE
known_encodings = []
labels = []
types = []
person_data = {}


# 📥 LOAD DATASET
def load_dataset():
    print("⏳ Loading dataset...")

    known_encodings.clear()
    labels.clear()
    types.clear()
    person_data.clear()

    for category in ["students", "criminals"]:
        path = os.path.join("dataset", category)

        if not os.path.exists(path):
            print(f"⚠️ Missing folder: {path}")
            continue

        for file in os.listdir(path):

            if not file.lower().endswith((".jpg", ".jpeg", ".png")):
                continue

            name = file.split('.')[0]
            img_path = os.path.join(path, file)

            try:
                img = face_recognition.load_image_file(img_path)

                # 🔥 Resize for speed + stability
                img = cv2.resize(img, (0, 0), fx=0.5, fy=0.5)

                # 🔥 Detect face locations
                face_locations = face_recognition.face_locations(img)

                if len(face_locations) == 0:
                    print(f"⚠️ No face in {file}")
                    continue

                # 🔥 Encode faces
                encodings = face_recognition.face_encodings(img, face_locations)

                if name not in person_data:
                    person_data[name] = {
                        "encodings": [],
                        "type": category
                    }

                for enc in encodings:
                    person_data[name]["encodings"].append(enc)

                print(f"✅ Loaded: {name} ({category})")

            except Exception as e:
                print(f"❌ Error loading {file}: {e}")

    # 🔥 TRAIN (AVERAGE ENCODINGS)
    for name, data in person_data.items():

        if len(data["encodings"]) == 0:
            continue

        avg_encoding = np.mean(data["encodings"], axis=0)

        known_encodings.append(avg_encoding)
        labels.append(name)
        types.append(data["type"])

        print(f"🧠 Trained: {name} ({data['type']})")

    print(f"✅ Dataset Ready | Persons: {len(labels)}")


# 🔍 RECOGNITION
def recognize(face_img):

    if len(known_encodings) == 0:
        return "Unknown", 0, "Unknown"

    try:
        # 🔥 Convert BGR → RGB
        rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)

        # 🔥 Resize for consistency
        rgb = cv2.resize(rgb, (0, 0), fx=0.5, fy=0.5)

        # 🔥 Get encoding (IMPORTANT FIX)
        encodings = face_recognition.face_encodings(rgb)

        if len(encodings) == 0:
            return "Unknown", 0, "Unknown"

        face_encoding = encodings[0]

        # 🔥 Compare with dataset
        distances = face_recognition.face_distance(known_encodings, face_encoding)

        best_index = np.argmin(distances)
        min_dist = distances[best_index]

        # 🔥 IMPROVED CONFIDENCE
        confidence = (1 - min_dist) * 100
        confidence = max(0, min(confidence, 100))
        confidence = round(confidence, 2)

        # 🎯 THRESHOLDS (VERY IMPORTANT)
        if min_dist < 0.45:
            return labels[best_index], confidence, types[best_index]

        elif min_dist < 0.6:
            return labels[best_index], confidence, types[best_index]

        return "Unknown", confidence, "Unknown"

    except Exception as e:
        print("❌ Recognition Error:", e)
        return "Unknown", 0, "Unknown"