# **GreenVision AI: Decision Support using Computer Vision**

## **Title of the Project**
**GreenVision AI: Decision Support using Computer Visionm**

---

## **Small Description**
A web app that finds pests in crop photos using AI, even when the photo is too dark or too bright.

---

## **About**
Farmers often take pest photos in bad lighting, and normal AI models struggle with them. Green Vision AI fixes this by training its detector on extra "dark" and "bright" versions of images created by another AI (called a GAN). You upload a photo or use your camera, and it draws boxes around the pests it finds. You can also compare a normal model against the lighting-improved model..


---

## **Features**
- Detects pests and shows boxes, confidence scores, and a pest count
- Tells you if the image is dark, normal, or bright
- Compare the Baseline model with the GAN-improved model
- Saves your scan history and lets you send feedback
- Works on mobile (rear and front camera)
- Includes tools to train and test your own models
  

---

## **Requirements**

### Operating System
- Windows or Ubuntu (64-bit recommended)

### Programming Language
- Python 3.11 or later
- JavaScript for the website part

### Backend Framework
- FastAPI (the server)
- SQLite (stores users and history)

### Machine Learning Libraries
- Ultralytics YOLO11 (detects pests)
- PyTorch (powers the AI)
- NumPy and Pillow (handle images)
- scikit-image, LPIPS, TorchMetrics (check quality of generated images)

### Visualization Libraries
- React (the user interface)
- Tailwind CSS (styling)

### Development Tools
- Vscode
- Git

### Other Dependencies

- PyYAML (model settings file)
- OpenCV system libraries 
- An email (SMTP) server (for password reset in production)
- Model weight files (baseline.pt, gan.pt, beetle.pt). If missing, public models download automatically.

---

## **System Architecture**
### **System Architecture Diagram**
<img width="2304" height="1728" alt="architecture diagram" src="https://github.com/user-attachments/assets/74e31ed8-2fc4-418f-aec8-1c2510a82bce" />



---

---
## **UML Diagrams**

---
### Usecase Diagram:
<img width="2688" height="1512" alt="usecase diagram" src="https://github.com/user-attachments/assets/0e66bf20-f852-424c-a28f-264f4af8eec7" />

---

---
### Sequence Diagram
<img width="2688" height="1512" alt="Sequence diagram" src="https://github.com/user-attachments/assets/3c3477da-c7e5-429f-8c90-9fb7369f0d50" />


---

---
### Class Diagram
<img width="2560" height="1600" alt="Class diagram" src="https://github.com/user-attachments/assets/6ef7751b-0b30-4789-a8c3-2ee09dee76c0" />


---

---

## **Output**


### **Output 1 – Home Dashboard**
<img width="1906" height="905" alt="Screenshot 2026-12-11 153430" src="https://github.com/user-attachments/assets/11489fb7-bd9b-4d73-a22c-3ea7a467a7e2" />

Shows a welcome screen with a personalized greeting, a short project overview (Detect, Understand, Review), and an "Open pest detector" button.

### **Output 2 – Pest Detector (Upload & Settings)**
<img width="1877" height="902" alt="Screenshot 2026-12-11 153444" src="https://github.com/user-attachments/assets/964bfaff-4e1d-4007-b32b-1bd8a9932ee2" />

Shows the detection page with image upload (drag and drop or camera), a confidence threshold control, and the "Run Pest Detection" button. The Single and Compare modes are at the top.


### **Output 3 – Single-Model Detection Result (Beetle Detection)**
<img width="1150" height="861" alt="Screenshot 2026-12-11 014856" src="https://github.com/user-attachments/assets/b97599ec-108d-4c98-9849-7db9ce6b3462" />

Shows beetles detected in a leaf image. The results include pest count (7), detected lighting (Normal, 121/255), inference time (147.6 ms), boxes with confidence percentages, and a table of class, confidence and bounding-box coordinates.


### **Output 4 – Multi-Model Detection Result (Aphids Detection)**
<img width="785" height="747" alt="Screenshot 2026-12-11 144047" src="https://github.com/user-attachments/assets/05b3383a-ef8a-4ba4-ba08-9ef8b1ba6a6a" />

Shows aphids detected by the Beetle & Larva and Baseline detectors together. The results include pest count (9), lighting, inference time, labeled boxes, and a table sorted by confidence. A warning notes that public fallback weights are active.


### **Output 5 – Product Page**
<img width="1881" height="910" alt="Screenshot 2026-12-11 153459" src="https://github.com/user-attachments/assets/eed42a29-7126-4b3c-b92a-9359c1079fdd" />

Shows what users get from a scan: annotated images, class names, confidence scores and lighting context. It also shows key figures (102 categories, 3 lighting labels, 4 output details) and the four analysis stages (Prepare image, Find candidates, Score and classify, Review annotated output).

### **Output 6 – Results & Scan History**
<img width="1906" height="928" alt="Screenshot 2026-12-11 153515" src="https://github.com/user-attachments/assets/5fb92813-bd19-4dc7-8171-7e865473e909" />

Shows a weekly activity chart (3 scans in one active day), the models used, and a history of past scans. Each entry has a thumbnail, time, lighting, brightness, detection count and a delete option.


---

## Model Comparison Chart (Smoke-Sample Inference)
<img width="1090" height="407" alt="Screenshot 2026-12-11 154247" src="https://github.com/user-attachments/assets/b575af8f-33fa-4b32-b4fd-55d798c3839a" />

Compares the Beetle detector and the IP102 pest detector on 9 sample images. The chart covers detections per image (1.1 vs 0.4), mean confidence (11.6% vs 14.0%) and CPU inference time (80.3 ms vs 213.7 ms).


---

## **Results and Impact**
Green Vision AI helps users find possible crop pests in photos quickly and review the results with confidence.
With annotated detection boxes, confidence scores, and automatic lighting checks (low, normal, or high), users can decide which parts of a field image need a closer look.
The system supports model comparison, scan history, and activity tracking. It also works on both desktop and mobile cameras, which makes pest monitoring simple and accessible for farmers and students.
This project demonstrates the growing potential of AI in smart agriculture and future precision-farming applications.

---

## **References**
- IP102: A Large-Scale Benchmark Dataset for Insect Pest Recognition
  Xiaoping Wu, Chi Zhan, Yu-Kun Lai, Ming-Ming Cheng, Jufeng Yang
- Deep Learning in Agriculture: A Survey
  Andreas Kamilaris, Francesc X. Prenafeta-Boldú
- Machine Learning in Agriculture: A Review
  Konstantinos G. Liakos, Patrizia Busato, Dimitrios Moshou, Simon Pearson, Dionysis Bochtis
- Using Deep Learning for Image-Based Plant Disease Detection
  Sharada P. Mohanty, David P. Hughes, Marcel Salathé
- Unpaired Image-to-Image Translation Using Cycle-Consistent Adversarial Networks
  Jun-Yan Zhu, Taesung Park, Phillip Isola, Alexei A. Efros
- A Survey on Image Data Augmentation for Deep Learning
  Connor Shorten, Taghi M. Khoshgoftaar
- YOLOv11: An Overview of the Key Architectural Enhancements
  Rahima Khanam, Muhammad Hussain

---
