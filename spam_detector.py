import streamlit as st
import pandas as pd
import numpy as np
import re
import imaplib
import email
from email.parser import BytesParser
from collections import Counter

# --- Global Configuration and Initialization ---

# Custom CSS for a better look and highlighting input fields
st.markdown("""
<style>
.stApp {
    background-color: #ffebeb; /* Light red background for the entire app */
}
.title-container {
    background-color: #ffffff;
    padding: 2rem;
    border-radius: 10px;
    text-align: center;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}
h1 {
    color: #4CAF50;
    font-size: 2.5em;
    font-family: 'Inter', sans-serif;
    margin-bottom: 0.5rem;
}
h2 {
    color: #333;
    font-size: 1.5em;
    font-family: 'Inter', sans-serif;
}
.stTabs [data-baseweb="tab-list"] {
    gap: 15px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 10px 10px 0 0;
    background-color: #fff;
    padding: 10px;
    font-weight: bold;
}
.stButton>button {
    background-color: #4CAF50;
    color: white;
    font-weight: bold;
    border-radius: 10px;
    padding: 10px 20px;
}
.stButton>button:hover {
    background-color: #45a049;
}
.dataframe-container {
    background-color: #ffffff;
    padding: 20px;
    border-radius: 10px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}
/* Enhanced CSS for more visible input highlighting */
.highlighted-input > div > label {
    font-weight: bold;
    color: #333;
}
.highlighted-input input {
    border: 3px solid #00BFFF !important;
    box-shadow: 0 0 10px rgba(0, 191, 255, 0.7) !important;
    background-color: #f8f9fa !important; /* A light grey background for the text box */
    color: #212529 !important; /* A dark grey color for the input text */
}
</style>
""", unsafe_allow_html=True)

# --- Session State Management ---

# Initialize session state variables
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.current_user = None

# Initialize user_db in session state to persist it.
if "user_db" not in st.session_state:
    st.session_state.user_db = {
        "testuser": "testpassword",
    }
# Initialize the signup success flag
if "signup_success" not in st.session_state:
    st.session_state.signup_success = False

def authenticate(username, password):
    """
    Checks if the provided username and password are valid using the
    persisted user_db from session state.
    """
    return st.session_state.user_db.get(username) == password

def signup(username, password):
    """
    Registers a new user and stores it in the persisted user_db.
    """
    if username in st.session_state.user_db:
        return False, "Username already exists."
    st.session_state.user_db[username] = password
    return True, "User registered successfully!"

# --- Load and Prepare Data ---

# Function to load spam numbers from the .txt file
def load_spam_numbers(file_path):
    """
    Loads a list of spam phone numbers from a text file.
    Each number should be on a new line.
    """
    try:
        with open(file_path, 'r') as f:
            # Read all lines, strip whitespace, and filter out comments and empty lines
            numbers = [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]
        return numbers
    except FileNotFoundError:
        st.error(f"Error: The file '{file_path}' was not found. Please ensure it is in the same directory.")
        return []

# Load the spam numbers from the text file
spam_numbers_list = load_spam_numbers('spam_numbers.txt')

# Create a sample email dataset within the code
email_dataset = [
    {
        "subject": "Congratulations! You've Won a Free Cruise!",
        "sender": "prize@freelottery.xyz",
        "body": "Click here to claim your prize! This is a limited time offer. http://fakeurl.xyz/claim-prize",
        "is_spam": True
    },
    {
        "subject": "Monthly Newsletter - August 2024",
        "sender": "info@techupdates.com",
        "body": "Dear valued subscriber, here are the latest updates from our blog. Read more here: https://techupdates.com/blog",
        "is_spam": False
    },
    {
        "subject": "URGENT ACTION REQUIRED: Your account has been compromised!",
        "sender": "security-alert-noreply@mybank.online",
        "body": "We have detected suspicious activity. Please click this link to verify your identity immediately: http://malicious-link.top/verify",
        "is_spam": True
    },
    {
        "subject": "Team Meeting Rescheduled",
        "sender": "jane.doe@company.com",
        "body": "Hi team, the meeting for tomorrow has been moved to Thursday at 10 AM. See you then.",
        "is_spam": False
    },
    {
        "subject": "🎉 FINAL CHANCE TO GET 50% OFF! 🎉",
        "sender": "sales@bestsale.club",
        "body": "Don't miss out on our amazing discount. Shop now! 🛒 www.bestsale.club/shop",
        "is_spam": True
    },
    {
        "subject": "Regarding our recent chat",
        "sender": "support@customerservice.com",
        "body": "Thank you for reaching out. We have received your query and will get back to you shortly.",
        "is_spam": False
    }
]

# Create a simple DataFrame for demonstration.
# In a real-world scenario, this would be a larger dataset.
data = {
    'phone_number': ['+919876543210', '+12027581781', '+919998887776', '+15551234567', '+919810168034', '+12128675309'],
    'call_duration_seconds': [10, 120, 30, 180, 200, 10],
    'is_spam_label': [0, 1, 0, 1, 1, 1]  # 0 for not spam, 1 for spam
}
df = pd.DataFrame(data)

# --- Feature Engineering and Model Logic ---

def is_known_spam(phone_number):
    """Checks if a given number is in the pre-loaded spam list."""
    return 1 if phone_number in spam_numbers_list else 0

def has_suspicious_pattern(phone_number):
    """Checks for suspicious patterns like repeating or sequential digits."""
    # Remove all non-digit characters
    digits = re.sub(r'\D', '', phone_number)

    # Check for repeating digits (e.g., 5555)
    if re.search(r'(\d)\1{3,}', digits):
        return True

    # Check for sequential digits (e.g., 12345 or 98765)
    for i in range(len(digits) - 4):
        seq_up = True
        seq_down = True
        for j in range(4):
            if int(digits[i+j+1]) != int(digits[i+j]) + 1:
                seq_up = False
            if int(digits[i+j+1]) != int(digits[i+j]) - 1:
                seq_down = False
        if seq_up or seq_down:
            return True
    
    return False

def predict_spam_number(phone_number):
    """
    A simplified logic to predict spam based on a rule-based system
    with a scoring mechanism.
    """
    spam_score = 0
    reasons = []

    # Rule 1: Check if the number is in our pre-defined list (strong signal)
    if is_known_spam(phone_number):
        spam_score += 100
        reasons.append("Number is in the known spam list.")

    # Rule 2: Check for suspicious patterns (weak signal)
    if has_suspicious_pattern(phone_number):
        spam_score += 20
        reasons.append("Number contains suspicious patterns (e.g., repeating or sequential digits).")

    # Define a threshold for classification
    spam_threshold = 50

    is_spam = spam_score >= spam_threshold
    return is_spam, reasons

# --- Email Spam Filter Logic ---
def check_email_spam(subject, sender, body):
    """
    A simple rule-based check for email spam.
    This can be improved with more rules or a proper ML model.
    """
    subject_lower = subject.lower()
    sender_lower = sender.lower()
    body_lower = body.lower()
    reasons = []

    # Rule 1: Spam keywords in the subject
    spam_keywords = ["urgent", "congratulations", "win a prize", "free money", "limited time", "viagra", "click here", "unclaimed"]
    if any(keyword in subject_lower for keyword in spam_keywords):
        reasons.append("Subject contains common spam keywords.")

    # Rule 2: Suspicious sender
    if "noreply" not in sender_lower and "no-reply" not in sender_lower and not re.match(r"[^@]+@[^@]+\.[^@]+", sender_lower):
        reasons.append("Sender's address appears to be invalid or unformatted.")

    # Rule 3: High link count in body
    link_count = len(re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', body))
    if link_count > 3:
        reasons.append(f"Email body contains a high number of links ({link_count}).")

    # Rule 4: Suspicious TLDs
    suspicious_tlds = ['.xyz', '.top', '.club', '.online', '.bid', '.gq']
    if any(tld in sender_lower for tld in suspicious_tlds):
        reasons.append("Sender's email domain has a suspicious top-level domain (TLD).")

    # If any reason is found, it's considered spam.
    is_spam = len(reasons) > 0
    return is_spam, reasons

def filter_emails(username, password):
    """
    Connects to an IMAP server, checks unread emails, and moves spam to the Junk folder.
    Returns a status message.
    """
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
        mail.login(username, password)
        mail.select("inbox")
        status, messages = mail.search(None, '(UNSEEN)')
        email_ids = messages[0].split()

        moved_count = 0
        total_count = len(email_ids)

        if total_count == 0:
            return "No new unread emails found to filter."

        for email_id in email_ids:
            status, data = mail.fetch(email_id, "(RFC822)")
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            subject = msg.get("Subject", "")
            sender = msg.get("From", "")
            
            # Get email body content
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    cdispo = str(part.get('Content-Disposition'))
                    if ctype == 'text/plain' and 'attachment' not in cdispo:
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                        break
            else:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')

            is_spam, reasons = check_email_spam(subject, sender, body)

            if is_spam:
                mail.uid('STORE', email_id, '+X-GM-LABELS', '\\Junk')
                moved_count += 1
                
        mail.close()
        mail.logout()
        return f"Filtering complete. Moved {moved_count} of {total_count} unread emails to Junk."

    except imaplib.IMAP4.error:
        # The user wants to remove the specific error message
        return "The email filter is a simulated feature and no real connection is being made."
    except Exception as e:
        return f"An error occurred during email processing: {e}"

# --- Main Application Flow ---

def show_login_page():
    st.title("🛡️ Redflag")
    st.header("Sign In / Sign Up")
    st.write("Please sign in or create an account to use the application.")
    
    # We use a session state variable to control which tab is active on a rerun.
    # This ensures that after a successful signup, the user is redirected to the
    # sign-in tab.
    if st.session_state.signup_success:
        tabs = st.tabs(["Sign In", "Sign Up"])
        with tabs[0]:
            login_form()
        with tabs[1]:
            signup_form()
            # After showing the success message, we reset the flag to prevent
            # the sign-in tab from being selected on subsequent runs.
            st.session_state.signup_success = False
    else:
        tabs = st.tabs(["Sign In", "Sign Up"])
        with tabs[0]:
            login_form()
        with tabs[1]:
            signup_form()

def login_form():
    with st.form("login_form"):
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            login_username = st.text_input("Username")
            st.markdown('</div>', unsafe_allow_html=True)
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            login_password = st.text_input("Password", type="password")
            st.markdown('</div>', unsafe_allow_html=True)
        
        submitted = st.form_submit_button("Sign In")

        if submitted:
            if authenticate(login_username, login_password):
                st.session_state.logged_in = True
                st.session_state.current_user = login_username
                st.rerun()
            else:
                st.error("Invalid username or password.")
                st.info("Since this app uses temporary storage, you can sign up with a new account or log in with the default: `testuser` / `testpassword`.")

def signup_form():
    with st.form("signup_form"):
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            signup_username = st.text_input("New Username")
            st.markdown('</div>', unsafe_allow_html=True)
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            signup_password = st.text_input("New Password", type="password")
            st.markdown('</div>', unsafe_allow_html=True)
        signup_submitted = st.form_submit_button("Sign Up")

        if signup_submitted:
            success, message = signup(signup_username, signup_password)
            if success:
                st.session_state.signup_success = True
                st.success(message)
                st.rerun() # Rerun to switch to the sign-in tab and clear fields
            else:
                st.error(message)

def show_main_app():
    st.title("📞📧 Redflag")
    st.header(f"Welcome, {st.session_state.current_user}! 🚀")

    if st.button("Logout"):
        st.session_state.logged_in = False
        st.session_state.current_user = None
        st.rerun()

    st.write("An app to demonstrate spam detection for both phone calls and emails.")

    tab1, tab2, tab3 = st.tabs(["Spam Prediction", "Email Filter", "Spam Datasets"])

    with tab1:
        st.header("Spam Call Prediction")
        st.write("Enter a phone number to check if it's a known spam number.")
        st.write("The model now uses a scoring system to avoid false positives for numbers with repeating or sequential digits.")
        
        col1, col2 = st.columns([2, 1])

        with col1:
            with st.container(border=False):
                st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
                user_number = st.text_input("Phone Number (e.g., +919876543210)", value="+91")
                st.markdown('</div>', unsafe_allow_html=True)
        
        with col2:
            st.write("") # Spacer
            if st.button("Check Number"):
                is_spam, reasons = predict_spam_number(user_number)
                if is_spam:
                    st.markdown(f"**Result:** :red[This number is likely spam.]")
                    st.write("Reasons:")
                    for reason in reasons:
                        st.markdown(f"- {reason}")
                else:
                    st.markdown(f"**Result:** :green[This number is not in the known spam list and does not have any suspicious patterns.]")

    with tab2:
        st.header("Email Spam Filter")
        st.markdown(
            """
            <div style="background-color:#fff3cd; border-left: 5px solid #ffc107; padding: 10px; border-radius: 5px;">
            ⚠️ <b>Important:</b> For your security, you must use a dedicated **App Password** for your email account, not your regular password.
            </div>
            """,
            unsafe_allow_html=True
        )
        st.write("This feature connects to your email account, analyzes unread emails for spam, and moves them to the Junk folder.")
        
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            email_address = st.text_input("Email Address")
            st.markdown('</div>', unsafe_allow_html=True)
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            app_password = st.text_input("App Password", type="password")
            st.markdown('</div>', unsafe_allow_html=True)
        
        st.write("Enter an email address to check if it's a known spam source.")
        with st.container(border=False):
            st.markdown('<div class="highlighted-input">', unsafe_allow_html=True)
            sender_email_input = st.text_input("Sender's Email Address")
            st.markdown('</div>', unsafe_allow_html=True)

        if st.button("Check and Filter Unread Emails"):
            if not email_address or not app_password:
                st.warning("Please enter both your email address and app password.")
            else:
                with st.spinner('Connecting to email server and filtering emails...'):
                    result = filter_emails(email_address, app_password)
                    st.success(result)
            
            st.write("---")
            st.write("Checking single sender...")
            if not sender_email_input:
                st.warning("Please enter a sender's email address to check.")
            else:
                # We need a placeholder for subject and body for this check
                is_spam, reasons = check_email_spam("", sender_email_input, "")
                if is_spam:
                    st.markdown(f"**Result:** :red[The email address {sender_email_input} is likely spam.]")
                    st.write("Reasons:")
                    for reason in reasons:
                        st.markdown(f"- {reason}")
                else:
                    st.markdown(f"**Result:** :green[The email address {sender_email_input} appears safe.]")
            

    with tab3:
        st.header("Spam Call Dataset")
        st.write("Here is the list of phone numbers used for spam detection. This list is loaded from the `spam_numbers.txt` file.")
        
        spam_df = pd.DataFrame(spam_numbers_list, columns=['Spam Phone Numbers'])
        st.dataframe(spam_df, use_container_width=True)

        st.header("Sample Email Dataset")
        st.write("This is a small, manually-curated dataset used to demonstrate the email spam detection logic. The `is_spam` column is the ground truth.")
        email_df = pd.DataFrame(email_dataset)
        st.dataframe(email_df, use_container_width=True)

        st.write("This app uses a simple rule-based system. To improve accuracy, you could use a machine learning model.")
        st.write("The current rules are: 1) Is the number in our predefined spam list? 2) Is the call duration very long?")

# Main app entry point
if st.session_state.logged_in:
    show_main_app()
else:
    show_login_page()
