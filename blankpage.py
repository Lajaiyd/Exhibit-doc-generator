#Doc Split script to extract "Exhibit" lines from a Google Doc and create a new doc with formatted headings.
import os
import re
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive"
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")


def get_credentials():
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(
            TOKEN_FILE, SCOPES
        )

    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_FILE, SCOPES
        )
        creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return creds


def extract_exhibit_lines(docs_service, document_id):
    doc = docs_service.documents().get(
        documentId=document_id
    ).execute()

    exhibits = []

    for element in doc["body"]["content"]:
        if "paragraph" not in element:
            continue

        text = ""
        for run in element["paragraph"].get("elements", []):
            text += run.get("textRun", {}).get("content", "")

        text = text.strip()
        if not text:
            continue

        # Only lines starting with "Exhibit"
        if re.match(r"^Exhibit\b", text, re.IGNORECASE):
            # Normalize "Exhibit" and remove dash
            cleaned = re.sub(
                r"^(Exhibit)[\s\-–—]*",
                r"\1 ",
                text,
                flags=re.IGNORECASE
            ).strip()

            # Split: "Exhibit X.X Rest of title"
            match = re.match(r"^(Exhibit\s+\S+)\s+(.*)$", cleaned)
            if match:
                label = match.group(1)

                # Remove leading dash / en-dash / em-dash from title
                title = re.sub(r"^[\s\-–—]+", "", match.group(2)).strip()

                exhibits.append((label, title))
    return exhibits


def create_heading_doc(exhibits):
    # Get OAuth credentials
    creds = get_credentials()

    # Build Docs API client
    docs_service = build("docs", "v1", credentials=creds)

    # Create new document
    new_doc = docs_service.documents().create(
        body={"title": "Exhibits"}
    ).execute()

    doc_id = new_doc["documentId"]

    requests = []
    index = 1  # Docs indices start at 1

    for i, (label, title) in enumerate(exhibits):


        # Start a new page for each exhibit (except first)

        if i > 0:
            requests.append({
                "insertPageBreak": {
                    "location": {"index": index}
                }
            })
            index += 1


        # Insert Text

        text = f"{label}\n\n{title}\n"

        requests.append({
            "insertText": {
                "location": {"index": index},
                "text": text
            }
        })

        end_index = index + len(label) + 2 + len(title)


        # Paragraph style: center + heading

        requests.append({
            "updateParagraphStyle": {
                "range": {
                    "startIndex": index,
                    "endIndex": end_index
                },
                "paragraphStyle": {
                    "alignment": "CENTER",
                    "namedStyleType": "HEADING_1"
                },
                "fields": "alignment,namedStyleType"

            }
        })


        # Text style: bold + Arial

        requests.append({
            "updateTextStyle": {
                "range": {
                    "startIndex": index,
                    "endIndex": end_index
                },
                "textStyle": {
                    "bold": True,
                    "weightedFontFamily": {
                        "fontFamily": "Arial"
                    }
                },
                "fields": "bold,weightedFontFamily"
            }
        })

        # Move index forward
        index = end_index + 1

    # Apply all changes
    docs_service.documents().batchUpdate(
        documentId=doc_id,
        body={"requests": requests}
    ).execute()

    print("New document created:")
    print(f"https://docs.google.com/document/d/{doc_id}/edit")




if __name__ == "__main__":
    SOURCE_DOC_ID = "USER_YOUR_SOURCE_DOCUMENT_ID_HERE"

    creds = get_credentials()
    docs_service = build("docs", "v1", credentials=creds)

    exhibits = extract_exhibit_lines(docs_service, SOURCE_DOC_ID)

    if not exhibits:
        print("No Exhibit lines found.")
    else:
        create_heading_doc(exhibits)
