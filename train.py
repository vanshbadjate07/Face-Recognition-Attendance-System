import face_recognition
import pickle
import os
import cv2

# Path to the dataset
# Structure: dataset/ROLL_NO/image.jpg OR dataset/ROLL_NO.jpg
DATASET_DIR = "dataset"
ENCODINGS_FILE = "encodings.pickle"

def train_model():
    print("[INFO] Starting training...")
    known_encodings = []
    known_names = []

    if not os.path.exists(DATASET_DIR):
        print(f"[ERROR] Dataset directory '{DATASET_DIR}' not found.")
        return

    # Loop over the image paths
    for file_name in os.listdir(DATASET_DIR):
        file_path = os.path.join(DATASET_DIR, file_name)
        
        name = None
        images_to_process = []

        # Case 1: Directory (dataset/101/...)
        if os.path.isdir(file_path):
            name = file_name
            for img_name in os.listdir(file_path):
                images_to_process.append(os.path.join(file_path, img_name))
        
        # Case 2: File (dataset/101.jpg)
        else:
            name = os.path.splitext(file_name)[0]
            # Skip hidden files like .DS_Store
            if file_name.startswith('.'): 
                continue
            images_to_process.append(file_path)

        for image_path in images_to_process:
            print(f"[INFO] Processing {name} ({image_path})...")
            
            try:
                # Load image
                image = cv2.imread(image_path)
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

                # Detect coordinates of faces
                boxes = face_recognition.face_locations(rgb, model="hog")

                # Compute encodings
                encodings = face_recognition.face_encodings(rgb, boxes)

                # Loop over the encodings
                for encoding in encodings:
                    known_encodings.append(encoding)
                    known_names.append(name)
            
            except Exception as e:
                print(f"[WARNING] Could not process {image_path}: {e}")

    print(f"[INFO] Serializing {len(known_encodings)} encodings...")
    data = {"encodings": known_encodings, "names": known_names}
    
    with open(ENCODINGS_FILE, "wb") as f:
        f.write(pickle.dumps(data))
    
    print(f"[INFO] Training finished. Encodings saved to {ENCODINGS_FILE}")

if __name__ == "__main__":
    train_model()
