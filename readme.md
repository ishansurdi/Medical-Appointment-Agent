# 🏥 AI Medical Scheduling Assistant

A professional, secure, and user-friendly Streamlit application for managing patient appointments, confirmations, reminders, and data exports in a medical practice.

---

## Table of Contents

- [🏥 AI Medical Scheduling Assistant](#-ai-medical-scheduling-assistant)
  - [Table of Contents](#table-of-contents)
  - [Project Overview](#project-overview)
  - [Features](#features)
  - [Application Flow](#application-flow)
  - [Setup \& Installation](#setup--installation)
    - [1. Clone the Repository](#1-clone-the-repository)
    - [2. Python Environment \& Dependencies](#2-python-environment--dependencies)
    - [3. Environment Variables (.env)](#3-environment-variables-env)
    - [4. Gmail App Password Setup](#4-gmail-app-password-setup)
    - [5. Data Files](#5-data-files)
    - [6. Running the Application](#6-running-the-application)
  - [File Structure](#file-structure)
  - [Security Notes](#security-notes)
  - [Troubleshooting](#troubleshooting)
  - [Contact \& GitHub](#contact--github)
  - [For questions, reach out to Ishan Surdi](#for-questions-reach-out-to-ishan-surdi)
  - [License](#license)

---

## Project Overview

The **AI Medical Scheduling Assistant** streamlines the process of booking medical appointments, confirming bookings, sending reminders, and exporting data for administrative use. It supports both new and returning patients, integrates insurance information, and automates communication via email and simulated SMS.

---

## Features

- **Multi-step Patient Intake:** Collects patient info, preferred doctor, and insurance details.
- **Fuzzy Doctor Matching:** Matches user input to available doctors using intelligent algorithms.
- **Slot Booking:** Handles both single and consecutive slot bookings for new/returning patients.
- **Automated Email Confirmation:** Sends confirmation emails with optional PDF attachments.
- **Simulated SMS & Email Reminders:** Sends reminders at multiple intervals before the appointment.
- **Data Export:** Exports appointment data to Excel and a simulated Calendly JSON file.
- **Session Management:** Prevents duplicate actions and supports booking multiple appointments.
- **Robust Exception Handling:** Ensures reliability and clear error reporting.

---

## Application Flow

1. **Patient Info:**  
   - User enters name, DOB, email, location, and preferred doctor.
   - System checks if patient is new or returning.

2. **Doctor Selection:**  
   - Fuzzy matches doctor name.
   - Displays available slots for selected doctor.

3. **Appointment Slot:**  
   - User selects a slot.
   - System reserves slot(s) (60 min for new, 30 min for returning).

4. **Insurance:**  
   - User enters insurance carrier, member ID, and group ID.

5. **Confirmation:**  
   - User reviews all details.
   - On confirmation, system:
     - Books slot(s) and updates schedule.
     - Sends confirmation email (with PDF for new patients).
     - Sends simulated reminders (email/SMS).
     - Exports appointment data.

---

## Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/ishansurdi/ai-medical-scheduler.git
cd ai-medical-scheduler
```

### 2. Python Environment & Dependencies

Ensure you have Python 3.10+ installed.

Install dependencies:

```bash
pip install -r requirements.txt
```

**Sample `requirements.txt`:**
```
streamlit
pandas
openpyxl
python-dotenv
```

### 3. Environment Variables (.env)

Create a `.env` file in your project root directory with the following content:

```
EMAIL_USER=your_email@gmail.com
EMAIL_PASS=your_app_password
```

**Do not use your regular Gmail password. See below for app password setup.**

### 4. Gmail App Password Setup

To securely send emails, you must use a Gmail App Password:

1. **Enable 2-Step Verification**  
   - Go to [Google Account Security](https://myaccount.google.com/security).
   - Turn on 2-Step Verification.

2. **Create an App Password**  
   - In your Google Account, go to "Security" > "Signing in to Google" > "App Passwords".
   - Select "Mail" as the app and "Windows Computer" as the device.
   - Generate the password and copy it.

3. **Update `.env`**  
   - Paste the app password as the value for `EMAIL_PASS`.

**Reference:**  
[Google: Sign in using App Passwords](https://support.google.com/accounts/answer/185833)

### 5. Data Files

- **patients.csv:**  
  - Columns: `patient_id,name,dob,email,location`
  - Path: `patient_doctor_files/patients.csv`
- **doctor_schedule.xlsx:**  
  - Columns: `Doctor,Date,Time,is_available,patient_id,appointment_id`
  - Path: `patient_doctor_files/doctor_schedule.xlsx`

If these files do not exist, the app will create empty versions.

### 6. Running the Application

Start the Streamlit app:

```bash
streamlit run main.py
```

- The app will open in your browser at [http://localhost:8501](http://localhost:8501).
- Follow the step-by-step interface to book appointments.

---

## File Structure

```
ai-medical-scheduler/
│
├── main.py
├── utils/
│   └── send_email_confirmation.py
├── patient_doctor_files/
│   ├── patients.csv
│   └── doctor_schedule.xlsx
├── static/
│   └── Form.pdf
├── calendly_sim.json
├── confirmed_appointments.xlsx
├── requirements.txt
├── .env
└── README.md
```

---

## Security Notes

- **Never commit your `.env` file or app passwords to public repositories.**
- Use Gmail App Passwords, not your main password.
- All patient data is stored locally; ensure compliance with privacy regulations.

---

## Troubleshooting

- **Email not sent:**  
  - Check `.env` and app password.
  - Ensure 2-Step Verification and App Password are set up.
- **Port issues:**  
  - If `localhost:8501` does not work, try `streamlit run main.py --server.port 8502`.
- **File errors:**  
  - Ensure `patients.csv` and `doctor_schedule.xlsx` exist or let the app create them.
- **Attachment issues:**  
  - Place `Form.pdf` in the `static/` directory for new patient emails.

---

## Contact & GitHub

- **GitHub Repository:**  
  [https://github.com/ishansurdi/ai-medical-scheduler](https://github.com/ishansurdi/ai-medical-scheduler)

- **Issues & Contributions:**  
  Please open issues or pull requests via GitHub.

- **Contact:**  
  For questions, reach out to [Ishan Surdi](https://www.linkedin.com/in/ishansurdiofficial)
---

## License

This project is provided for educational and demonstration purposes.  
For production use, ensure compliance with all relevant privacy and security regulations.

---