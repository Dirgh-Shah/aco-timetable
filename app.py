import gradio as gr
from aco_timetable import generate_timetable
import pandas as pd
import random
import matplotlib.colors as mcolors
from io import BytesIO
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER
import tempfile
from datetime import datetime, timedelta
import shutil # New import

MAX_COURSES = 10

# ---------------- UTIL: VALIDATION -----------------
def _parse_time_or_error(s: str, label: str):
    fmt = "%H:%M"
    try:
        return datetime.strptime(s.strip(), fmt)
    except Exception:
        raise ValueError(f"Invalid {label}. Use HH:MM (e.g., 08:00).")


def _validate_positive_int(x, label: str):
    try:
        xi = int(x)
    except Exception:
        raise ValueError(f"{label} must be an integer.")
    if xi <= 0:
        raise ValueError(f"{label} must be > 0.")
    return xi


def _validate_positive_float(x, label: str):
    try:
        xf = float(x)
    except Exception:
        raise ValueError(f"{label} must be a number.")
    if xf <= 0:
        raise ValueError(f"{label} must be > 0.")
    return xf


# ---------------- PDF CREATION -----------------
def create_pdf(pivot_table, day_order, room_order_str):
    """Return a BytesIO PDF (Hugging Face friendly)."""
    from reportlab.lib.units import mm
    file_buffer = BytesIO()
    file_buffer.name = "Generated_Timetable.pdf"  # <-- Important for Hugging Face compatibility

    doc = SimpleDocTemplate(
        file_buffer,
        pagesize=landscape(letter),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = styles["Heading1"]
    title_style.alignment = TA_CENTER
    title = Paragraph(
        f"<b>Generated Timetable</b><br/><font size=12>Days: {', '.join(day_order)} | Rooms: {', '.join(room_order_str)}</font>",
        title_style,
    )

    columns = ["Time Slot"] + [f"{day}\nRoom {room}" for day, room in pivot_table.columns]

    # Prepare table data, including styling for breaks
    table_data = []
    for timeslot, row in pivot_table.iterrows():
        row_data = [Paragraph(str(timeslot), styles["Normal"]) ]
        is_break_row = "Break" in str(timeslot)
        for cell in row:
            if is_break_row:
                row_data.append(Paragraph("", styles["Normal"]))  # Break rows have empty cells
            else:
                row_data.append(Paragraph(str(cell).replace(",", " ").replace("(", "\n("), styles["Normal"]))
        table_data.append(row_data)

    table_data.insert(0, [Paragraph(h, styles["Heading5"]) for h in columns])

    elements = [title, Spacer(1, 12)]

    # Split table for multi-page PDF
    max_cols_per_table = 6
    for start in range(1, len(columns), max_cols_per_table):
        subset_cols = [columns[0]] + columns[start : start + max_cols_per_table]
        subset_data = [[r[0]] + r[start : start + max_cols_per_table] for r in table_data]

        table = Table(subset_data, repeatRows=1)

        table_style = TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.white),  # Header background
            ]
        )

        # Color code breaks
        for i, timeslot in enumerate(pivot_table.index):
            if "Break" in str(timeslot):
                table_style.add("BACKGROUND", (0, i + 1), (-1, i + 1), colors.lightgrey)

        table.setStyle(table_style)
        elements.append(table)
        if start + max_cols_per_table < len(columns):
            elements.append(PageBreak())

    doc.build(elements)
    file_buffer.seek(0)
    return file_buffer      # return BytesIO instead of writing to disk


# ---------------- TIME SLOT GENERATOR -----------------
def generate_time_slots(start, end, slots_per_day, lecture_duration, break_duration, break_freq_hours):
    """
    Fixed-duration lectures; insert breaks exactly after break_freq_hours of lecture time.
    """
    start_dt = _parse_time_or_error(start, "Day Start Time")
    end_dt = _parse_time_or_error(end, "Day End Time")

    if end_dt <= start_dt:
        raise ValueError("End time must be after start time.")

    slots_per_day = _validate_positive_int(slots_per_day, "Slots per Day")
    lecture_duration = _validate_positive_int(lecture_duration, "Lecture Duration (minutes)")
    break_duration = _validate_positive_int(break_duration, "Break Duration (minutes)")
    break_freq_hours = _validate_positive_float(break_freq_hours, "Break every X hours")

    slots = []
    current_time = start_dt
    lectures_scheduled = 0
    minutes_since_last_break = 0

    while lectures_scheduled < slots_per_day:
        end_lecture = current_time + timedelta(minutes=lecture_duration)
        if end_lecture > end_dt:
            break  # don't overflow the day
        slots.append(f"{current_time.strftime('%H:%M')} - {end_lecture.strftime('%H:%M')}")
        current_time = end_lecture
        lectures_scheduled += 1
        minutes_since_last_break += lecture_duration

        if minutes_since_last_break >= break_freq_hours * 60 and lectures_scheduled < slots_per_day:
            slots.append(f"Break ({break_duration} min)")
            current_time += timedelta(minutes=break_duration)
            minutes_since_last_break = 0

    return slots


# ---------------- TIMETABLE GENERATION -----------------
def generate_timetable_ui(
    num_courses,
    course_names,
    teacher_names,
    slots_per_day,
    num_rooms,
    num_days,
    num_iterations,
    evaporation_rate,
    num_ants,
    start_time,
    end_time,
    lecture_duration,
    break_duration,
    break_freq_hours,
):
    try:
        n = _validate_positive_int(num_courses, "Number of Courses")
        spd = _validate_positive_int(slots_per_day, "Slots per Day")
        nr = _validate_positive_int(num_rooms, "Number of Rooms")
        nd = _validate_positive_int(num_days, "Number of Days")
        nit = _validate_positive_int(num_iterations, "Iterations")
        evap = float(evaporation_rate)  # allow 0<evap<=1 (validated in algo if needed)
        na = _validate_positive_int(num_ants, "Number of Ants")

        # Time slots (validated inside)
        time_slots = generate_time_slots(
            start_time, end_time, spd, int(lecture_duration), int(break_duration), float(break_freq_hours)
        )

        # Guard: ensure we have enough labeled slots for mapping indices 1..spd
        lecture_slots_count = sum(1 for s in time_slots if "Break" not in str(s))
        if lecture_slots_count < spd:
            return (
                "Not enough lecture slots fit between start and end time with the given durations/breaks.",
                None,
                None,
            )

    except ValueError as e:
        return str(e), None, None

    courses = [c for c in course_names[:n]]
    teachers = [t for t in teacher_names[:n]]

    if any(not c for c in courses):
        return "Please enter all course names.", None, None
    if any(not t for t in teachers):
        return "Please assign a teacher to each course.", None, None

    teacher_map = dict(zip(courses, teachers))

    # Generate timetable via ACO backend
    df, score, _ = generate_timetable(
        n,
        courses,
        spd,
        nr,
        nd,
        nit,
        evap,
        na,
        teacher_map,
    )

    # Map numeric slot index -> labeled time slot (only for lecture slots, skip breaks in label list)
    lecture_labels = [s for s in time_slots if "Break" not in str(s)]
    slot_map = {i + 1: lecture_labels[i] for i in range(spd)}
    df["Time Slot"] = df["Time Slot"].map(slot_map)

    df["Teacher"] = df["Course"].map(teacher_map)
    df["Course_Teacher"] = df["Course"] + " (" + df["Teacher"].fillna("") + ")"

    default_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    day_order = default_days[:nd] if nd <= len(default_days) else [f"Day {i+1}" for i in range(nd)]
    df["Day"] = pd.Categorical(df["Day"], categories=day_order, ordered=True)
    df = df.sort_values(["Day", "Time Slot", "Room"])

    room_order = sorted(df["Room"].unique())
    room_order_str = [str(r) for r in room_order]

    pivot_multi = df.pivot_table(
        index="Time Slot",
        columns=["Day", "Room"],
        values="Course_Teacher",
        aggfunc=lambda x: " / ".join(x),
        fill_value="",
    )

    # Reindex to include breaks rows in the display (for consistent look)
    full_timeslot_index = pd.Index(time_slots, name="Time Slot")
    pivot_multi = pivot_multi.reindex(full_timeslot_index, fill_value="")

    flat_cols = [f"{d} - Room {r}" for d, r in pivot_multi.columns]
    df_display = pivot_multi.copy()
    df_display.columns = flat_cols
    df_display.reset_index(inplace=True)

    # Color code
    unique_courses = list(pd.unique(df["Course"].tolist()))
    palette = [
        "#C8CEEE",
        "#E8DAF0",
        "#F3E4F5",
        "#FCDCE1",
        "#D8BEE5",
        "#A7ABDE",
        "#CBAACB",
        "#ECD5E3",
        "#F3B0C3",
        "#FFC8A2",
    ]
    course_colors = {
        c: (palette[i] if i < len(palette) else random.choice(list(mcolors.CSS4_COLORS.values())))
        for i, c in enumerate(unique_courses)
    }

    html_tables = []
    cols = df_display.columns.tolist()
    max_cols_per_table = 6
    for start in range(1, len(cols), max_cols_per_table):
        subset_cols = [cols[0]] + cols[start : start + max_cols_per_table]
        subset_df = df_display[subset_cols]

        html_table = "<table style='border-collapse: collapse; width:100%; margin-bottom:20px'>"
        html_table += "<tr>"
        for col in subset_df.columns:
            html_table += f"<th style='border:1px solid black;padding:4px'>{col}</th>"
        html_table += "</tr>"
        for _, row in subset_df.iterrows():
            html_table += "<tr>"
            for col in subset_df.columns:
                cell_val = row[col]
                bg = "white"

                if "Break" in str(row["Time Slot"]):
                    bg = "#D3D3D3"
                    cell_val = "" if col != "Time Slot" else row["Time Slot"]
                else:
                    for c in unique_courses:
                        if c in str(cell_val):
                            bg = course_colors[c]
                            break

                html_table += f"<td style='border:1px solid black;padding:4px;background-color:{bg}'>{cell_val}</td>"
            html_table += "</tr>"
        html_table += "</table>"
        html_tables.append(html_table)

    combined_html = "".join(html_tables)
    pdf_buffer = create_pdf(pivot_multi, day_order, room_order_str)  # BytesIO

    # NEW: Create a temporary file and write the BytesIO object to it.
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    shutil.copyfileobj(pdf_buffer, temp_file)
    temp_file.close()
    
    # Return the path to the temporary file
    return f"Timetable generated! Score: {score}", combined_html, temp_file.name


# ---------------- GRADIO INTERFACE -----------------
with gr.Blocks(css=".gradio-container {max-width: 1200px !important;}") as demo:
    gr.Markdown("<h1 style='text-align:center'>ACO TimeTable Generator</h1>")

    with gr.Accordion("What do these parameters mean?", open=False):
        gr.HTML("""
    <div style="max-height:250px; overflow-y:auto; padding-right:10px;">
        <h2>About This Timetable Generator</h2>
        <p>This app uses <b>Ant Colony Optimization (ACO)</b> to create an optimal timetable based on your inputs.</p>

        <h3>Key Parameters</h3>
        <ul>
            <li><b>Lecture Duration</b>: Length of each lecture in minutes. All lectures will be scheduled for exactly this duration.</li>
            <li><b>Break After Every (Hours)</b>: Inserts breaks at regular intervals to avoid long continuous sessions.</li>
            <li><b>Constraints</b>: The app ensures no teacher, course, or room is double-booked.</li>
            <li><b>Evaporation Rate</b>: Increases by <b>0.1</b> each iteration, up to the value you specify.<br>
                - Lower values = more exploration (tries many different solutions).<br>
                - Higher values = faster convergence and better results. (focuses on the best solutions found so far).</li>
            <li><b>Iterations</b>: Number of times the algorithm refines the timetable.<br>
                - More = potentially better solutions, but longer runtime.</li>
            <li><b>Ants</b>: Number of candidate solutions (ants) evaluated per iteration.<br>
                - More = wider search each iteration, but takes longer.</li>
        </ul>

        <p>Fill in the details below, and click <b>Generate Timetable</b> to see your optimized schedule!</p>
    </div>
    """)
        
    with gr.Tab("Quick Start Guide"):
        gr.Markdown("""
### **How to Use This App**
1. **Go to the Inputs Tab** and fill in:
    - Number of Courses, Rooms, Days, and Slots.
    - Lecture Duration, Start & End Times.
    - Break frequency and duration.
    - Algorithm parameters (Iterations, Ants, Evaporation Rate).

2. **Add Course & Teacher Names** in the "Courses & Teachers" section.

3. **Click Generate Timetable** to:
    - View your timetable in the Timetable tab.
    - Download a PDF version in the Download tab.

---

### **Tips for Best Results**
- Use at least **400+ iterations** and **20+ ants** for balanced solutions.
- Set a reasonable day start and end time to avoid scheduling issues.
- Keep the evaporation rate between 2 and 3 to get the best results. Try different evaporation rates to see how solutions improve.

Enjoy generating optimized timetables!
    """)



    with gr.Tab("Inputs"):
        with gr.Row():
            with gr.Column():
                num_courses = gr.Number(label="Number of Courses", value=3, precision=0)
                slots_per_day = gr.Number(label="Slots per Day", value=5, precision=0)
                num_rooms = gr.Number(label="Number of Rooms", value=2, precision=0)
                num_days = gr.Number(label="Number of Days", value=5, precision=0)
            with gr.Column():
                num_iterations = gr.Number(label="Iterations", value=400, precision=0, step=50)
                evaporation_rate = gr.Number(label="Evaporation Rate", value=1, precision=2, step=0.01)
                num_ants = gr.Number(label="Number of Ants", value=20, precision=0)

        with gr.Row():
            with gr.Column():
                lecture_duration = gr.Number(label="Lecture Duration (minutes)", value=90, precision=0)
                start_time = gr.Textbox(label="Day Start Time (HH:MM)", value="08:00")
                end_time = gr.Textbox(label="Day End Time (HH:MM)", value="16:00")
            with gr.Column():
                break_duration = gr.Number(label="Break Duration (minutes)", value=15, precision=0)
                break_freq_hours = gr.Number(label="Break every X hours", value=2, precision=1)

        with gr.Accordion("Courses & Teachers", open=True):
            with gr.Row():
                with gr.Column():
                    course_inputs = [gr.Textbox(label=f"Course {i+1}", visible=True) for i in range(MAX_COURSES)]
                with gr.Column():
                    teacher_inputs = [gr.Textbox(label=f"Teacher {i+1}", visible=True) for i in range(MAX_COURSES)]
        generate_btn = gr.Button("Generate Timetable")

    with gr.Tab("Timetable"):
        result_text = gr.Markdown()
        result_table = gr.HTML()

    with gr.Tab("Download"):
        pdf_file = gr.File(label="Download PDF", file_types=[".pdf"])  # accepts BytesIO

    # ---------------- DYNAMIC VISIBILITY -----------------
    def update_inputs(n):
        n = int(n)
        updates = []
        for i in range(MAX_COURSES):
            if i < n:
                updates.append(gr.update(visible=True, interactive=True))
            else:
                updates.append(gr.update(visible=False, value=""))
        return updates + updates

    num_courses.change(
        update_inputs,
        inputs=num_courses,
        outputs=course_inputs + teacher_inputs,
    )

    # ---------------- WRAPPER FUNCTION -----------------
    def wrapper_function(num_courses, *all_inputs):
        all_course_names = list(all_inputs[:MAX_COURSES])
        all_teacher_names = list(all_inputs[MAX_COURSES : 2 * MAX_COURSES])
        spd = all_inputs[20]
        nr = all_inputs[21]
        nd = all_inputs[22]
        nit = all_inputs[23]
        evap = all_inputs[24]
        na = all_inputs[25]
        lec = all_inputs[26]
        st = all_inputs[27]
        et = all_inputs[28]
        bd = all_inputs[29]
        bfh = all_inputs[30]

        return generate_timetable_ui(
            num_courses, all_course_names, all_teacher_names, spd, nr, nd, nit, evap, na, st, et, lec, bd, bfh,)

    generate_btn.click(
        fn=wrapper_function,
        inputs=[
            num_courses
        ]
        + course_inputs
        + teacher_inputs
        + [slots_per_day, num_rooms, num_days, num_iterations, evaporation_rate, num_ants, lecture_duration, start_time, end_time, break_duration,
            break_freq_hours,
        ],
        outputs=[result_text, result_table, pdf_file],
    )

# On Hugging Face Spaces, no special launch args required
if __name__ == "__main__":
    demo.launch()