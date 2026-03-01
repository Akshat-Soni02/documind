import os
import requests
import json
import time
import jwt

# --- 1. Extract data from the webhook payload ---
# In a real application, you would parse the incoming webhook JSON.
# For this example, we'll hardcode the values from your provided file.
webhook_payload = {
  "pull_request": {
    "base": {
      "sha": "8bae8611477c739171322d263831fd67629dbcf6"
    },
    "head": {
      "sha": "c214a836098a6884b5440126192a19c034df0749"
    }
  },
  "repository": {
    "full_name": "Akshat-Soni02/events-test-repo"
  }
}

repo_full_name = webhook_payload["repository"]["full_name"]
base_sha = webhook_payload["pull_request"]["base"]["sha"]
head_sha = webhook_payload["pull_request"]["head"]["sha"]

# --- 2. Authenticate as a GitHub App to get an installation token ---

def get_github_app_installation_token():
    """Authenticates as a GitHub App and returns an installation access token."""
    try:
        app_id = os.environ["GITHUB_APP_ID"]
        installation_id = os.environ["GITHUB_INSTALLATION_ID"]
        private_key_path = os.environ["GITHUB_PRIVATE_KEY_PATH"]
    except KeyError as e:
        print(f"ERROR: Environment variable {e} not set for GitHub App authentication.")
        exit(1)

    with open(private_key_path, 'r') as key_file:
        private_key = key_file.read()

    # 1. Generate the JSON Web Token (JWT)
    payload = {
        "iat": int(time.time()),      # Issued at time
        "exp": int(time.time()) + 600, # Expiration time (10 minutes)
        "iss": app_id                 # Issuer: your app's ID
    }
    app_jwt = jwt.encode(payload, private_key, algorithm="RS256")

    # 2. Exchange the JWT for an installation access token
    token_url = f"https://api.github.com/app/installations/{installation_id}/access_tokens"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {app_jwt}",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    
    response = requests.post(token_url, headers=headers)
    response.raise_for_status()
    
    # 3. Return the installation token
    return response.json()["token"]


installation_token = get_github_app_installation_token()

# The API endpoint for comparing two commits
api_url = f"https://api.github.com/repos/{repo_full_name}/compare/{base_sha}...{head_sha}"

# Headers for authentication and to request the diff format
# We now use the short-lived installation token for authorization
headers = {
    "Accept": "application/vnd.github.v3.diff",
    "Authorization": f"Bearer {installation_token}",
    "X-GitHub-Api-Version": "2022-11-28"
}

# --- 3. Make the API call and print the result ---
print(f"Fetching diff from: {api_url}")

try:
    response = requests.get(api_url, headers=headers)
    response.raise_for_status()  # Raises an HTTPError for bad responses (4xx or 5xx)

    # The response text will be the unified diff
    diff_content = response.text
    print("\n--- PULL REQUEST DIFF ---")
    print(diff_content)
    print("--- END OF DIFF ---\n")

except requests.exceptions.HTTPError as http_err:
    print(f"HTTP error occurred: {http_err}")
    print(f"Response body: {response.text}")
except Exception as err:
    print(f"An other error occurred: {err}")
