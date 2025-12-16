import datetime
import os.path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# --- Configuration Constants ---
# If modifying these scopes, delete the file token.json before running.
SCOPES = ['https://www.googleapis.com/auth/calendar'] 
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.json'
CALENDAR_ID = 'primary' # Use 'primary' for your main calendar

# --- Core Functions (API Toolkit for AI Agent) ---

def authenticate_google_service():
    """
    Handles Google OAuth2 authentication using the Desktop App flow. 
    It checks for existing tokens, refreshes them if expired, or initiates 
    the browser-based authorization flow if no token is found.
    
    NOTE: The first time this runs, manual user sign-in and authorization in a 
    browser window will be required.

    Args:
        None

    Returns:
        tuple[str, object | None]: A tuple containing a detailed status message 
        (e.g., "SUCCESS:...") and the initialized Google Calendar API service 
        object, or None if authentication failed.
    """
    creds = None
    
    # 1. Check for existing token
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    # 2. Handle expired token or no token
    if not creds or not creds.valid:
        try:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    CREDENTIALS_FILE, SCOPES)
                print("--- ATTENTION ---")
                print(f"Please check your browser to sign in and authorize the application.")  # noqa: F541
                creds = flow.run_local_server(port=0) 
                print("Authorization successful. Token saved.")
                
            # 3. Save the new/refreshed credentials
            with open(TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())
                
        except FileNotFoundError:
            return f"ERROR: '{CREDENTIALS_FILE}' not found. Please ensure your Desktop App JSON is in the project folder.", None
        except Exception as e:
            return f"ERROR during authentication: {e}", None

    # Initialize and return the service object
    try:
        service = build('calendar', 'v3', credentials=creds)
        return "SUCCESS: Google Calendar service initialized.", service
    except Exception as e:
        return f"ERROR: Could not build Google Calendar service: {e}", None


def create_calendar_event(service, summary, description, date_str, start_time_str, end_time_str, timezone, attendees_str):
    """
    Creates a new meeting event on the primary Google Calendar and includes a Google Meet link.
    Sends notifications to all attendees.
    
    Args:
        service (object): The authenticated Google Calendar service object.
        summary (str): The title of the event.
        description (str): Detailed text description of the event.
        date_str (str): The event date, format must be 'YYYY-MM-DD'.
        start_time_str (str): The event start time, format must be 'HH:MM' (24-hour).
        end_time_str (str): The event end time, format must be 'HH:MM' (24-hour).
        timezone (str): The IANA time zone identifier (e.g., 'America/Los_Angeles', 'Asia/Kolkata').
        attendees_str (str): A comma-separated string of attendee email addresses.

    Returns:
        str: A detailed status message starting with 'SUCCESS:' (including the Meet link) 
             or 'ERROR:' if the API call fails.
    """
    
    start_time = f'{date_str}T{start_time_str}:00'
    end_time = f'{date_str}T{end_time_str}:00'
    
    # Convert comma-separated emails to the required list of dictionaries
    attendee_list = [{'email': email.strip()} for email in attendees_str.split(',') if email.strip()]

    event = {
        'summary': summary,
        'description': description,
        'start': {'dateTime': start_time, 'timeZone': timezone},
        'end': {'dateTime': end_time, 'timeZone': timezone},
        'attendees': attendee_list,
        'conferenceData': {
            'createRequest': {
                'requestId': 'meeting-request-' + str(datetime.datetime.now().timestamp()).replace('.', ''),
                'conferenceSolutionKey': {'type': 'hangoutsMeet'}
            },
        },
        'reminders': {'useDefault': True},
    }

    try:
        event = service.events().insert(
            calendarId=CALENDAR_ID, 
            body=event,
            conferenceDataVersion=1,
            sendNotifications=True 
        ).execute()
        
        meet_link = event.get('conferenceData', {}).get('entryPoints', [{}])[0].get('uri', 'No Meet link generated.')
        return f"SUCCESS: Meeting '{summary}' created. Link: {meet_link}. View: {event.get('htmlLink')}"
        
    except HttpError as error:
        return f"ERROR: An API error occurred during creation: {error}"


def search_calendar_events(service, start_date: datetime.date, end_date: datetime.date, keyword: str = ""):
    """
    Searches for events within a specified date range and optionally filters by a keyword 
    found in the event title or description. The search is ordered by start time.

    Args:
        service (object): The authenticated Google Calendar service object.
        start_date (datetime.date): The start date of the search window (inclusive).
        end_date (datetime.date): The end date of the search window (inclusive).
        keyword (str, optional): A term to search for in event summaries or descriptions. Defaults to "".

    Returns:
        dict: A dictionary with the following structure:
            - 'status' (str): "SUCCESS", "INFO" (if no events found), or "ERROR".
            - 'message' (str): Human-readable status or count message.
            - 'events' (list[dict]): A list of events found, where each event is a dictionary 
              containing simplified keys:
                - 'Summary' (str): Event title (Name). This is mapped to the 'ID'.
                - 'ID' (str): The unique Google Calendar event ID required for modifications/deletions.
                - 'Start Time' (str): RFC3339 datetime string (e.g., '2025-12-13T10:00:00+05:30').
                - 'End Time' (str): RFC3339 datetime string.
                - 'Attendees' (list[str]): List of attendee emails.
                - 'Location' (str): Event location string.
    """
    
    time_min = start_date.isoformat() + 'T00:00:00Z'
    time_max = end_date.isoformat() + 'T23:59:59Z'

    try:
        events_result = service.events().list(
            calendarId=CALENDAR_ID, 
            timeMin=time_min,
            timeMax=time_max,
            q=keyword, 
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        if not events:
            return {"status": "INFO", "message": "No events found in the selected date range.", "events": []}

        # Structure data for AI agent readability, prioritizing Summary over ID (as requested)
        data = []
        for event in events:
            start = event['start'].get('dateTime', event['start'].get('date'))
            end = event['end'].get('dateTime', event['end'].get('date'))
            
            attendees = [a.get('email', '') for a in event.get('attendees', [])]

            data.append({
                'Summary': event.get('summary', 'No Title'), # Name (mapped to ID)
                'ID': event['id'], # ID (required for API actions)
                'Start Time': start,
                'End Time': end,
                'Attendees': attendees,
                'Location': event.get('location', ''),
            })

        return {"status": "SUCCESS", "message": f"Found {len(data)} events.", "events": data}

    except HttpError as error:
        return {"status": "ERROR", "message": f"An API error occurred during search: {error}", "events": []}


def modify_calendar_event(service, event_id: str, summary: str, description: str, date_str: str, start_time_str: str, end_time_str: str, timezone: str, attendees_str: str):
    """
    Updates all specified details (title, time, attendees, etc.) of an existing calendar event.
    The Google Meet link and reminders remain unchanged unless explicitly handled by the Google API during update.

    Args:
        service (object): The authenticated Google Calendar service object.
        event_id (str): The unique ID of the event to modify (obtained via search).
        summary (str): The new title of the event.
        description (str): The new description of the event.
        date_str (str): The new event date, format must be 'YYYY-MM-DD'.
        start_time_str (str): The new event start time, format must be 'HH:MM' (24-hour).
        end_time_str (str): The new event end time, format must be 'HH:MM' (24-hour).
        timezone (str): The new IANA time zone identifier (e.g., 'America/Los_Angeles').
        attendees_str (str): A comma-separated string of attendee email addresses.

    Returns:
        str: A detailed status message starting with 'SUCCESS:' (including the view link) 
             or 'ERROR:' if the API call fails.
    """
    try:
        # 1. Fetch the existing event
        event = service.events().get(calendarId=CALENDAR_ID, eventId=event_id).execute()

        # 2. Prepare updated fields
        start_time = f'{date_str}T{start_time_str}:00'
        end_time = f'{date_str}T{end_time_str}:00'
        attendee_list = [{'email': email.strip()} for email in attendees_str.split(',') if email.strip()]
        
        # 3. Apply updates to the event object
        event['summary'] = summary
        event['description'] = description
        event['start']['dateTime'] = start_time
        event['end']['dateTime'] = end_time
        event['start']['timeZone'] = timezone
        event['end']['timeZone'] = timezone
        event['attendees'] = attendee_list

        # 4. Execute the update
        updated_event = service.events().update(
            calendarId=CALENDAR_ID, 
            eventId=event_id, 
            body=event
        ).execute()
        
        return f"SUCCESS: Event '{summary}' updated. View: {updated_event.get('htmlLink')}"

    except HttpError as error:
        return f"ERROR: Error modifying event {event_id}: {error}"


def delete_calendar_event(service, event_id: str):
    """
    Permanently deletes a calendar event using its unique ID.

    Args:
        service (object): The authenticated Google Calendar service object.
        event_id (str): The unique ID of the event to delete (obtained via search).

    Returns:
        str: A detailed status message starting with 'SUCCESS:' or 'ERROR:' if the API call fails.
    """
    try:
        service.events().delete(calendarId=CALENDAR_ID, eventId=event_id).execute()
        return f"SUCCESS: Event '{event_id}' deleted."
    except HttpError as error:
        return f"ERROR: Error deleting event {event_id}: {error}"