\# Happy Routes - Tourism App



Happy Routes is a Flask-based tourism web application designed to help travelers explore destinations, manage trip planning, connect with local guides, and use emergency safety features during travel.



\## Features



\- Traveler registration and login

\- OTP-based email verification

\- Destination pages for multiple tourist locations

\- Budget calculator

\- Travel route suggestions

\- Stay and itinerary pages

\- SOS emergency support page

\- Safety monitoring with check-in flow

\- Guide registration and guide login

\- Guide booking system

\- Guide dashboard for accepting traveler requests

\- SQLite database for storing users, guides, and bookings



\## Destinations Included



\- Kashmir

\- Uttarakhand

\- Himachal

\- Goa

\- Punjab

\- Rajasthan

\- Kerala

\- Ladakh

\- Meghalaya

\- Sikkim



\## Tech Stack



\- Python

\- Flask

\- Flask-CORS

\- SQLite

\- HTML

\- CSS

\- JavaScript



\## Project Structure



```bash

tourism-app/

├── backend/

│   ├── app.py

│   └── guide\_backend.py

├── static/

│   ├── images/

│   └── js/

├── templates/

│   ├── destination\_pages/

│   ├── index.html

│   ├── login.html

│   ├── register.html

│   ├── guide\_login.html

│   ├── guide\_register.html

│   ├── guide\_dashboard.html

│   ├── guide\_booking.html

│   ├── booking.html

│   ├── budget.html

│   ├── itinerary.html

│   ├── sos.html

│   └── ...

├── tests/

├── happy\_routes.db

├── requirements.txt

└── README.md

\# Installation

Clone the repository:

git clone https://github.com/YOUR\_USERNAME/YOUR\_REPO.git

cd YOUR\_REPO

Create and activate a virtual environment:

Windows

python -m venv venv

venv\\Scripts\\activate

macOS/Linux

python3 -m venv venv

source venv/bin/activate

Install dependencies:

pip install -r requirements.txt

Run the Application

Start the main Flask app with:



python backend/app.py

The application will run at:



http://127.0.0.1:5000

Guide Module

The guide functionality is integrated through guide\_backend.py and registered as a Flask blueprint inside the main application.



It includes:



Guide registration

Guide login

Guide dashboard

Traveler-to-guide booking requests

Pre-seeded guide profiles for demo use

Database

The app uses SQLite and stores data in:



\# happy\_routes.db

It includes tables for:



Users

Safety monitoring

Tour guides

Guide bookings

Safety and SOS Features

Happy Routes includes safety-focused features such as:



Safety monitoring status tracking

Automatic safety check prompts

SOS trigger support

Guardian/emergency contact handling

Email and WhatsApp alert integration support through environment variables

Environment Variables

You can configure the app using environment variables such as:



HAPPY\_ROUTES\_SECRET\_KEY

HAPPY\_ROUTES\_SENDER\_EMAIL

HAPPY\_ROUTES\_APP\_PASSWORD

SOS\_GMAIL\_SENDER

SOS\_GMAIL\_PASSWORD

SOS\_ADMIN\_EMAIL

SOS\_ADMIN\_CALL\_NUMBER

CALLMEBOT\_API\_KEY

SOS\_WHATSAPP\_ALERT\_NUMBER

TWILIO\_ACCOUNT\_SID

TWILIO\_AUTH\_TOKEN

TWILIO\_FROM\_NUMBER

SAFETY\_PROMPT\_INTERVAL\_SECONDS

SAFETY\_RESPONSE\_TIMEOUT\_SECONDS

Testing

Run tests with:



pytest

If pytest is not installed, install it with:



pip install pytest

Requirements

Dependencies listed in requirements.txt:



Flask==3.0.0

Flask-Cors==5.0.0

Werkzeug==3.0.1

Notes

The project currently uses SQLite for local storage.

Some emergency integrations depend on external credentials and API setup.

The app runs in debug mode during development.

\#Author

Created as a tourism application project for travel planning, guide support, and traveler safety.



