from utils import get_gsheet_client

lead_database_tool_description = {
    "toolSpec": {
        "name": "add_lead_to_database",
        "description": "Adds a new lead to the database with contact information and inquiry details.",
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "phone_number": {
                        "type": "string",
                        "description": "The phone number of the lead.",
                    },
                    "user_name": {
                        "type": "string",
                        "description": "The name of the lead.",
                    },
                    "inquiry": {
                        "type": "string",
                        "description": "The inquiry or message from the lead.",
                    },
                },
                "required": ["phone_number", "user_name", "inquiry"],
            },
        },
    }
}

def parse_and_run_add_lead_to_sheet(tool_use_id, input):
    """
    Parses the given tool inputs, to pass to the tool, and return the tool result formatted for Bedrock Converse API
    :param tool_use_id: The tool use id to uniquely identify the tool use
    :param input: The tool inputs, {phone_number: str, user_name: str, inquiry: str}
    :return: The tool result formatted for Bedrock Converse API
    """
    phone_number = input.get("phone_number", "")
    user_name = input.get("user_name", "")
    inquiry = input.get("inquiry", "")
    
    result = append_leads_to_google_sheet(phone_number, user_name, inquiry)
    
    tool_result = {
        "toolUseId": tool_use_id,
        "content": [
            {
                "json": {
                    "result": result
                }
            }
        ]
    }
    tool_result_message = {
        "role": "user",
        "content": [{"toolResult": tool_result}],
    }
    return tool_result_message

def append_leads_to_google_sheet(phone_number: str, user_name: str, inquiry: str) -> str:
    """
    Appends leads obtained from the user to a Google Sheet.
    """
    try:
        client = get_gsheet_client()
        
        sheet_url = "your_google_sheet_url_here"  # استبدل هذا برابط الشيت الخاص بك
        sheet = client.open_by_url(sheet_url).sheet1

        row = [phone_number, user_name, inquiry]
        sheet.append_row(row)
        
        return "Leads added successfully."
    
    except Exception as e:
        return f"Error: {e}"
