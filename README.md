# ACO Timetable Generator

An **Ant Colony Optimization (ACO)**-based timetable generator built with **Gradio**.  
Generates optimized academic timetables based on user-defined constraints like course count, room availability, lecture duration, and breaks.

## **Features**
- Fully automated **ACO-based timetable generation**
- User-defined:
  - Number of courses, rooms, and days
  - Lecture duration, daily start/end times
  - Break frequency and duration
  - ACO parameters (iterations, ants, evaporation rate)
- **PDF download** of the generated timetable
- **Clean, interactive UI** with parameter explanations

## **How to Use**
1. Open the **Quick Start Guide** tab for instructions.
2. Configure your timetable in the **Inputs** tab.
3. Click **Generate Timetable**.
4. View results in **Timetable** and download as PDF in **Download**.

## **Deploy on Hugging Face**
1. Create a new Space on Hugging Face.
2. Select **Gradio** as the SDK.
3. Upload:
   - `app.py`
   - `aco_timetable.py`
   - `requirements.txt`
   - `README.md`
4. Commit & Deploy. Your app will go live in minutes.

---

## **Tech Stack**
- **Python** (ACO algorithm)
- **Gradio** (UI)
- **Pandas** (data handling)
- **ReportLab** (PDF generation)

---

## **Example Output**
*(Insert a screenshot of the Timetable tab or PDF here)*

---

## **Author**
Developed by [Your Name]
