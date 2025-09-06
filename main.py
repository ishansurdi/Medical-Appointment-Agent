import streamlit as st
import pandas as pd
from datetime import datetime, time
import uuid
import re
from difflib import get_close_matches
from utils.send_email_confirmation import send_email
import os
import json

# --- Streamlit Page Config ---
st.set_page_config(
    page_title="AI Medical Scheduling Assistant",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

def init_session_state():
    """
    Initialize Streamlit session state variables.
    """
    if 'step' not in st.session_state:
        st.session_state.step = 0
    if 'patient_info' not in st.session_state:
        st.session_state.patient_info = {}
    if 'appointment_details' not in st.session_state:
        st.session_state.appointment_details = {}
    if 'patients_df' not in st.session_state:
        st.session_state.patients_df = None
    if 'doctor_schedule_df' not in st.session_state:
        st.session_state.doctor_schedule_df = None

@st.cache_data
def load_data():
    """
    Load patient and doctor schedule data from files.
    Returns:
        patients_df (pd.DataFrame): Patient data.
        doctor_schedule_df (pd.DataFrame): Doctor schedule data.
    """
    try:
        patients_df = pd.read_csv('patient_doctor_files/patients.csv')
    except Exception:
        st.warning("patients.csv missing or empty. Creating empty dataset.")
        patients_df = pd.DataFrame(columns=['patient_id', 'name', 'dob', 'email', 'location'])

    try:
        doctor_schedule_df = pd.read_excel('patient_doctor_files/doctor_schedule.xlsx')
    except Exception:
        st.warning("doctor_schedule.xlsx missing or empty. Creating empty dataset.")
        doctor_schedule_df = pd.DataFrame(columns=['Doctor', 'Date', 'Time', 'is_available', 'patient_id', 'appointment_id'])

    for col, default in [('is_available', True), ('patient_id', pd.NA), ('appointment_id', ""), ('Date', pd.NaT)]:
        if col not in doctor_schedule_df.columns:
            doctor_schedule_df[col] = default

    doctor_schedule_df['Date'] = pd.to_datetime(doctor_schedule_df['Date'], errors='coerce').dt.date
    return patients_df, doctor_schedule_df

def validate_email(email):
    """
    Validate email format.
    Args:
        email (str): Email address.
    Returns:
        bool: True if valid, False otherwise.
    """
    if not email or not isinstance(email, str):
        return False
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email) is not None

def fuzzy_match_doctor(input_name, doctor_list):
    """
    Fuzzy match doctor name from list.
    Args:
        input_name (str): Input doctor name.
        doctor_list (list): List of doctor names.
    Returns:
        str or None: Closest match or None.
    """
    if not input_name.strip():
        return None
    for doc in doctor_list:
        if doc.strip().lower() == input_name.strip().lower():
            return doc
    matches = get_close_matches(input_name, doctor_list, n=1, cutoff=0.6)
    return matches[0] if matches else None

def patient_lookup(name, dob, patients_df):
    """
    Lookup patient by name and DOB.
    Args:
        name (str): Patient name.
        dob (str): Date of birth.
        patients_df (pd.DataFrame): Patient data.
    Returns:
        tuple: (is_returning, patient_id)
    """
    if patients_df.empty:
        return False, None
    match = patients_df[(patients_df['name'].str.lower() == name.lower()) & (patients_df['dob'] == dob)]
    if not match.empty:
        return True, match.iloc[0]['patient_id']
    return False, None

def parse_time(val):
    """
    Parse time string to datetime.time.
    Args:
        val (str or time): Time value.
    Returns:
        time: Parsed time.
    Raises:
        ValueError: If format is unrecognized.
    """
    if isinstance(val, time):
        return val
    val = str(val).strip()
    for fmt in ("%I:%M %p", "%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(val, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized time format: {val}")

def get_available_slots(doctor, schedule_df):
    """
    Get available slots for a doctor.
    Args:
        doctor (str): Doctor name.
        schedule_df (pd.DataFrame): Schedule data.
    Returns:
        pd.DataFrame: Available slots.
    """
    return schedule_df[(schedule_df['Doctor'] == doctor) & (schedule_df['is_available'])][['Date', 'Time']].reset_index(drop=True)

def book_calendar_slot(doctor, date, time_val, patient_id, schedule_df, is_returning):
    """
    Book a calendar slot for a patient.
    Args:
        doctor (str): Doctor name.
        date (str or date): Appointment date.
        time_val (str or time): Appointment time.
        patient_id (int or None): Patient ID.
        schedule_df (pd.DataFrame): Schedule data.
        is_returning (bool): Is returning patient.
    Returns:
        tuple: (updated_schedule_df, appointment_id or None)
    """
    idx = schedule_df[
        (schedule_df['Doctor'] == doctor) &
        (schedule_df['Date'] == pd.to_datetime(date).date()) &
        (schedule_df['Time'] == time_val) &
        (schedule_df['is_available'] == True)
    ].index

    if idx.empty:
        return schedule_df, None

    idx = idx[0]
    appt_id = "A" + uuid.uuid4().hex[:8].upper()
    duration = 30 if is_returning else 60
    slots_to_block = [idx]

    if duration == 60:
        next_idx = idx + 1
        if next_idx in schedule_df.index:
            t_curr = parse_time(schedule_df.loc[idx, 'Time'])
            t_next = parse_time(schedule_df.loc[next_idx, 'Time'])
            if (datetime.combine(datetime.min, t_next) - datetime.combine(datetime.min, t_curr)).seconds == 1800:
                slots_to_block.append(next_idx)
            else:
                return schedule_df, None
        else:
            return schedule_df, None

    for s in slots_to_block:
        schedule_df.loc[s, 'is_available'] = False
        schedule_df.loc[s, 'patient_id'] = patient_id if patient_id is not None else pd.NA
        schedule_df.loc[s, 'appointment_id'] = appt_id

    return schedule_df, appt_id

def save_calendar(schedule_df, file_path='patient_doctor_files/doctor_schedule.xlsx'):
    """
    Save the updated schedule to Excel.
    Args:
        schedule_df (pd.DataFrame): Schedule data.
        file_path (str): File path.
    Returns:
        bool: True if saved, False otherwise.
    """
    try:
        schedule_df.to_excel(file_path, index=False)
        return True
    except Exception as e:
        st.error(f"Error saving calendar: {e}")
        return False

def export_to_calendly(appointment):
    """
    Export appointment data to a simulated Calendly JSON file.
    Args:
        appointment (dict): Appointment details.
    Returns:
        bool: True if exported, False otherwise.
    """
    slot_time = str(appointment['time']) if not isinstance(appointment['time'], str) else appointment['time']
    try:
        data = {
            "name": appointment['patient_name'],
            "email": appointment['email'],
            "date": str(appointment['date']),
            "time": slot_time,
            "doctor": appointment['doctor'],
            "appointment_id": appointment['appointment_id']
        }
        with open('calendly_sim.json', 'a') as f:
            f.write(json.dumps(data) + "\n")
        return True
    except Exception as e:
        st.error(f"Could not export to Calendly: {e}")
        return False

def send_sms_mock(phone, message):
    """
    Simulate sending an SMS message.
    Args:
        phone (str): Phone number.
        message (str): Message content.
    """
    st.info(f"📱 SMS sent to {phone}: {message}")

def run_simulated_reminders(patient_info, appt_details):
    """
    Simulate sending appointment reminders.
    Args:
        patient_info (dict): Patient information.
        appt_details (dict): Appointment details.
    Returns:
        list: Status messages.
    """
    reminders = [
        {"label": "72 hours before", "type": "Regular"},
        {"label": "24 hours before", "type": "Action Required"},
        {"label": "6 hours before", "type": "Final Action"},
    ]
    status_list = []
    for i, r in enumerate(reminders, 1):
        subj = f"Reminder {i}: Appointment with {appt_details['doctor']}"
        body = (
            f"Dear {patient_info['name']},\nThis is a {r['type']} reminder.\n"
            f"Date: {appt_details['date']}\nTime: {appt_details['time']}\n"
        )
        try:
            if patient_info.get('email'):
                send_email(patient_info['email'], subj, body)
                status_list.append(f"✅ Reminder {i} sent to {patient_info['email']}")
            if patient_info.get('phone'):
                send_sms_mock(patient_info['phone'], body[:120] + "...")
        except Exception as e:
            status_list.append(f"❌ Could not send reminder {i}: {e}")
    return status_list

def main():
    """
    Main Streamlit app logic.
    """
    init_session_state()

    # Reset logic (if implemented)
    if st.session_state.get("reset_requested", False):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.session_state.step = 0
        st.rerun()

    # Prevent Step 4 actions after reset
    if st.session_state.get('just_reset'):
        del st.session_state['just_reset']
        st.session_state.step = 0
        st.rerun()

    # Load data
    if st.session_state.patients_df is None or st.session_state.doctor_schedule_df is None:
        st.session_state.patients_df, st.session_state.doctor_schedule_df = load_data()

    st.title("🏥 AI Medical Scheduling Assistant")
    st.markdown("---")

    steps = ["Patient Info", "Doctor Selection", "Appointment Slot", "Insurance", "Confirmation"]
    st.progress(min(st.session_state.step / (len(steps) - 1), 1.0))
    st.subheader(f"Step {st.session_state.step + 1}: {steps[st.session_state.step]}")

    # Step 0: Patient Info
    if st.session_state.step == 0:
        with st.form("patient_form"):
            name = st.text_input("Full Name", placeholder="John Doe")
            dob = st.date_input("Date of Birth", min_value=datetime(1900, 1, 1), max_value=datetime.today())
            email = st.text_input("Email", placeholder="john.doe@email.com")
            location = st.text_input("Location", placeholder="New York")
            doctor_input = st.text_input("Preferred Doctor", placeholder="Dr. Smith")
            submitted = st.form_submit_button("Continue")

            if submitted:
                errors = []
                if len(name.split()) < 2:
                    errors.append("Enter first and last name")
                if not validate_email(email):
                    errors.append("Enter valid email")
                if not location.strip():
                    errors.append("Location required")
                if not doctor_input.strip():
                    errors.append("Preferred doctor required")

                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    available_doctors = st.session_state.doctor_schedule_df['Doctor'].dropna().unique().tolist()
                    matched_doctor = fuzzy_match_doctor(doctor_input, available_doctors)
                    if not matched_doctor:
                        st.error(f"Doctor '{doctor_input}' not found. Available: {available_doctors}")
                    else:
                        dob_str = dob.strftime('%Y-%m-%d')
                        is_returning, patient_id = patient_lookup(name, dob_str, st.session_state.patients_df)
                        st.session_state.patient_info = {
                            'name': name,
                            'dob': dob_str,
                            'email': email,
                            'location': location,
                            'doctor': matched_doctor,
                            'is_returning': is_returning,
                            'patient_id': patient_id
                        }
                        st.info(
                            f"**The following details will be carried forward:**\n\n"
                            f"- **Name:** {name}\n"
                            f"- **Date of Birth:** {dob_str}\n"
                            f"- **Email:** {email}\n"
                            f"- **Location:** {location}\n"
                            f"- **Preferred Doctor:** {matched_doctor}\n"
                            f"- **Patient Type:** {'Returning' if is_returning else 'New'}"
                        )
                        st.session_state.step = 1
                        st.rerun()

    # Step 1: Doctor Selection & Available Slots
    elif st.session_state.step == 1:
        doctor = st.session_state.patient_info['doctor']
        st.write(f"Great! Now let's find available appointment slots with **{doctor}**.")

        available_slots = get_available_slots(doctor, st.session_state.doctor_schedule_df)

        if available_slots.empty:
            st.error(f"No available slots for {doctor}. Please try again later.")
            if st.button("Start Over"):
                st.session_state.step = 0
                st.session_state.patient_info = {}
                st.rerun()
        else:
            st.subheader(f"Available slots for {doctor}:")
            slot_options = [
                f"{row['Date']} at {row['Time']}" for _, row in available_slots.iterrows()
            ]
            selected_slot_text = st.selectbox(
                "Select an appointment slot:",
                slot_options,
                key="selected_slot"
            )
            if selected_slot_text:
                selected_index = slot_options.index(selected_slot_text)
                selected_slot = available_slots.iloc[selected_index]
                st.write("### Selected Appointment:")
                st.write(f"**Doctor:** {doctor}")
                st.write(f"**Date:** {selected_slot['Date']}")
                st.write(f"**Time:** {selected_slot['Time']}")
                duration = 30 if st.session_state.patient_info['is_returning'] else 60
                st.write(f"**Duration:** {duration} minutes ({'Returning' if st.session_state.patient_info['is_returning'] else 'New'} patient)")
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("← Back to Patient Info"):
                        st.session_state.step = 0
                        st.rerun()
                with col2:
                    if st.button("Confirm Slot Selection →"):
                        st.session_state.appointment_details = {
                            'date': selected_slot['Date'],
                            'time': selected_slot['Time'],
                            'doctor': doctor,
                            'duration': duration
                        }
                        st.session_state.step = 2
                        st.rerun()

    # Step 2: Insurance Information
    elif st.session_state.step == 2:
        st.write("Next, I'll need some insurance information to complete your appointment.")
        with st.form("insurance_form"):
            st.subheader("Insurance Details")
            carrier = st.text_input("Insurance Carrier", placeholder="Blue Cross Blue Shield")
            member_id = st.text_input("Member ID", placeholder="ABC123456789")
            group_id = st.text_input("Group ID", placeholder="GRP987654321")
            col1, col2 = st.columns(2)
            back_button = col1.form_submit_button("← Back to Slot Selection")
            continue_button = col2.form_submit_button("Continue →")
            if back_button:
                st.session_state.step = 1
                st.rerun()
            if continue_button:
                errors = []
                if not carrier.strip():
                    errors.append("Insurance carrier is required")
                if not member_id.strip():
                    errors.append("Member ID is required")
                if not group_id.strip():
                    errors.append("Group ID is required")
                if errors:
                    for error in errors:
                        st.error(error)
                else:
                    st.session_state.patient_info.update({
                        'insurance_carrier': carrier,
                        'member_id': member_id,
                        'group_id': group_id
                    })
                    st.session_state.step = 3
                    st.rerun()

    # Step 3: Final Confirmation & Booking
    elif st.session_state.step == 3:
        st.write("### Final Confirmation")
        st.write("Please review all information before confirming your appointment:")
        patient_info = st.session_state.patient_info
        appt_details = st.session_state.appointment_details
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Patient Information")
            st.write(f"**Name:** {patient_info['name']}")
            st.write(f"**Date of Birth:** {patient_info['dob']}")
            st.write(f"**Email:** {patient_info['email']}")
            st.write(f"**Location:** {patient_info['location']}")
            st.write(f"**Patient Type:** {'Returning' if patient_info['is_returning'] else 'New'}")
            st.subheader("Insurance Information")
            st.write(f"**Carrier:** {patient_info['insurance_carrier']}")
            st.write(f"**Member ID:** {patient_info['member_id']}")
            st.write(f"**Group ID:** {patient_info['group_id']}")
        with col2:
            st.subheader("Appointment Details")
            st.write(f"**Doctor:** {appt_details['doctor']}")
            st.write(f"**Date:** {appt_details['date']}")
            st.write(f"**Time:** {appt_details['time']}")
            st.write(f"**Duration:** {appt_details['duration']} minutes")
        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("← Back to Insurance"):
                st.session_state.step = 2
                st.rerun()
        with col2:
            if st.button("🎯 Confirm Appointment", type="primary"):
                with st.spinner("Processing your appointment..."):
                    updated_schedule, appt_id = book_calendar_slot(
                        appt_details['doctor'],
                        appt_details['date'],
                        appt_details['time'],
                        patient_info['patient_id'],
                        st.session_state.doctor_schedule_df,
                        patient_info['is_returning']
                    )
                    if appt_id:
                        st.session_state.doctor_schedule_df = updated_schedule
                        save_calendar(updated_schedule)
                        st.session_state.appointment_details['appointment_id'] = appt_id
                        st.session_state.step = 4
                        st.rerun()
                    else:
                        st.error("Sorry, the selected slot is no longer available. Please select a different slot.")
                        st.session_state.step = 1
                        st.rerun()

    # Step 4: Success & Reminders
    elif st.session_state.step == 4:
        st.balloons()
        st.success("🎉 Appointment Successfully Booked!")
        patient_info = st.session_state.patient_info
        appt_details = st.session_state.appointment_details
        st.subheader("Appointment Confirmation")
        info_card = (
            f"**Appointment ID:** {appt_details['appointment_id']}\n\n"
            f"**Patient:** {patient_info['name']}\n"
            f"**Doctor:** {appt_details['doctor']}\n"
            f"**Date:** {appt_details['date']}\n"
            f"**Time:** {appt_details['time']}\n"
            f"**Duration:** {appt_details['duration']} minutes\n\n"
            f"**Insurance:** {patient_info['insurance_carrier']} ({patient_info['member_id']})"
        )
        st.info(info_card)
        try:
            attachment = 'static/Form.pdf' if not patient_info['is_returning'] else None
            subject = "Your Appointment Confirmation"
            body = (
                f"Dear {patient_info['name']},\n\n"
                f"Your appointment with {appt_details['doctor']} is confirmed.\n"
                f"Date: {appt_details['date']}\n"
                f"Time: {appt_details['time']}\n"
                f"Appointment ID: {appt_details['appointment_id']}\n\n"
                "Please arrive 10 minutes early and bring your insurance card.\n"
            )
            if not patient_info['is_returning']:
                body += "As a new patient, kindly fill out the attached intake form and bring it with you.\n\n"
            body += "Best regards,\nYour Clinic"
            send_email(patient_info['email'], subject, body, attachment=attachment)
            st.success(f"📧 Confirmation email sent to {patient_info['email']}")
        except Exception as e:
            st.error(f"Could not send confirmation email: {e}")
        with st.spinner("Setting up reminders..."):
            reminder_status = run_simulated_reminders(patient_info, appt_details)
            for status in reminder_status:
                st.write(status)
        with st.spinner("Saving appointment data..."):
            if not patient_info['is_returning']:
                try:
                    new_id = int(st.session_state.patients_df['patient_id'].max()) + 1 if not st.session_state.patients_df.empty else 1000
                except Exception:
                    new_id = 1000
                patient_info['patient_id'] = new_id
                new_row = {
                    'patient_id': new_id,
                    'name': patient_info['name'],
                    'dob': patient_info['dob'],
                    'email': patient_info['email'],
                    'location': patient_info['location']
                }
                st.session_state.patients_df = pd.concat([st.session_state.patients_df, pd.DataFrame([new_row])], ignore_index=True)
                st.session_state.patients_df.to_csv('patient_doctor_files/patients.csv', index=False)
            appointment_export = {
                'Patient_ID': [patient_info['patient_id']],
                'Patient_Name': [patient_info['name']],
                'Date_of_Birth': [patient_info['dob']],
                'Email': [patient_info['email']],
                'Location': [patient_info['location']],
                'Is_New_Patient': [not patient_info['is_returning']],
                'Doctor': [appt_details['doctor']],
                'Appointment_Date': [appt_details['date']],
                'Appointment_Time': [appt_details['time']],
                'Insurance_Carrier': [patient_info['insurance_carrier']],
                'Member_ID': [patient_info['member_id']],
                'Group_ID': [patient_info['group_id']],
                'Appointment_ID': [appt_details['appointment_id']]
            }
            appt_df = pd.DataFrame(appointment_export)
            file_path = 'patient_doctor_files/confirmed_appointments.xlsx'
            try:
                if os.path.exists(file_path):
                    existing_df = pd.read_excel(file_path)
                    appt_df = pd.concat([existing_df, appt_df], ignore_index=True)
                appt_df.to_excel(file_path, index=False)
            except Exception as e:
                st.error(f"Could not save appointment data: {e}")
            export_to_calendly({
                'patient_name': patient_info['name'],
                'email': patient_info['email'],
                'date': appt_details['date'],
                'time': appt_details['time'],
                'doctor': appt_details['doctor'],
                'appointment_id': appt_details['appointment_id']
            })
        st.success("✅ All data saved successfully!")
        st.info("If you want to book another appointment, please refresh the page. Thank you!")

if __name__ == "__main__":
    main()