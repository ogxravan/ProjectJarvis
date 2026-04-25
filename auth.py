import sys
sys.path.insert(0, '.')
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/calendar']

flow = InstalledAppFlow.from_client_secrets_file(
    'credentials/google_credentials.json', SCOPES
)

# This opens browser on port 8080 instead
creds = flow.run_local_server(port=8080, prompt='consent')

import pickle
with open('credentials/token.pickle', 'wb') as f:
    pickle.dump(creds, f)

print("SUCCESS — token saved")