import gspread
from oauth2client.service_account import ServiceAccountCredentials

# إعداد صلاحيات الوصول إلى Google Sheets
def get_gsheet_client():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)  # أو `service_account.json` حسب ما لديك
    client = gspread.authorize(creds)
    return client
