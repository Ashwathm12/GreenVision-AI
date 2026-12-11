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
![alt text](outputs/architecture.png)


---

---
## **UML Diagrams**

---
![alt text](outputs/usecase-uml.png)

---

---

![alt text](outputs/sequence-uml.png)

---

---

![alt text](outputs/class-uml.png)

---

---

## **Output**


### **Output 1 – Progress overview**
![alt text](outputs/progress-over.png)
Displays daily activity overview, including steps, calories, and sleep patterns.

### **Output 2 - Calorie intake & macros**

![alt text](outputs/calorie-macros.png)
Displays the calorie intake and macros distribution.


### **Output 3 – Prediction & Recommendations**
![alt text](outputs/prediction.png)
Shows AI-based predictions for the next 7 days along with personalized suggestions.


### **Output 4 - Goals & achieved targets**
![alt text](outputs/goals.png)
Shows the goals and achieved targets to keep and stay focused


### **Output 5 - Personalized recommendations**
![alt text](outputs/AI-insights.png)
Shows and fetch the values from the macros and calories and suggest the recommendations based on the values


---

## **Prediction Accuracy**
![alt text](outputs/overall_performance.png)


---

## **Results and Impact**
LifeTrack enhances overall health awareness by providing users with meaningful insights about their daily habits and long-term behavior patterns.

With visual trend analysis and weekly predictions, users can make informed lifestyle adjustments.  
The system supports goal tracking, encourages healthier routines, and simplifies wellness monitoring—integrating technology seamlessly into daily health management.

This project demonstrates the growing potential of AI in personal healthcare and future smart-wellness applications.

---

## **References**
A Review of the Role of Artificial Intelligence in Healthcare
     Ahmed Al Kuwaiti 1,*, Khalid Nazer 2,3, Abdullah Al-Reedy 4, Shaher Al-Shehri 5, Afnan Al-Muhanna 6,7, Arun Vijay Subbarayalu 8, Dhoha Al Muhanna 9, Fahad A Al-Muhanna 10,11


Artificial Intelligence and Machine Learning Technologies for Personalized Nutrition: A Review
     by Dimitris Tsolakidis,Lazaros P. Gymnopoulos and Kosmas Dimitropoulos

---
