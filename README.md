# Pawfect Match

**CCC181 · App Development and Emerging Technologies · Group Final Project**

Pawfect Match is a local pet adoption web application. Adopters browse fictional pets in Iligan City, save favorites and submit care plans. Shelter staff review requests and maintain the pet catalog.

## Team members

- Lujain Andam
- Denore, John Laurence
- Descallar, Maria Abygail
- Icmat, May Ann

## Run on Windows

1. If using GitHub, select **Code → Download ZIP**. Right-click the ZIP in Downloads and choose **Extract All**.
2. Open the extracted folder containing this README. Keep the **public** folder intact.
3. Double-click **START.bat**. It checks for Python 3.10 or newer and opens the app in your default browser. No pip or npm installs are required.
4. Keep the terminal open. If the browser stays closed, visit [the local app](http://127.0.0.1:8000/). Press Ctrl+C in the terminal to stop the server.

If the launcher cannot find Python, install [Python for Windows](https://www.python.org/downloads/windows/) with the launcher or PATH option, then reopen START.bat. You can also open a terminal in the extracted folder and run the following command.

~~~powershell
py -3 server.py --open
~~~

On macOS or Linux, run the following command with Python 3.10 or newer.

~~~sh
python3 server.py --open
~~~

For a busy port, append **--port 8080** to either command. Always start the Python server. Opening index.html directly or serving the files on GitHub Pages leaves the API unavailable.

## Try the demo

1. Choose **Cats**, open **Mango** and select **Apply to adopt Mango**.
2. In the sign-in window, click **Adopter** under **Open a classroom demo**. The sample profile opens immediately.
3. Select a home type, enter a fictional care plan of at least ten characters and click **Send application**. The application appears as **Pending**.
4. Select **Sign out → Sign in → Shelter staff**. Approve the request and confirm. Under **Pet listings**, Mango now appears as **Adopted**.
5. Sign out. Choose **Sign in → Adopter → My applications** to see **Approved**. The public catalog now has eight pets.
6. To test another account, use **Create an adopter account** with fictional details and a throwaway password. Only staff can review other people's applications.

A later demo can use another available pet. To start with new sample records while keeping previous data, set the **PAW_DB** environment variable to a new file path before launching the server. For example, in PowerShell run the following commands from the project directory.

~~~powershell
$env:PAW_DB = "$env:TEMP\pawfect-$([guid]::NewGuid()).sqlite3"
py -3 server.py --open
~~~

## Architecture and code guide

| Layer | Implementation | Responsibilities |
| --- | --- | --- |
| Browser UI | public/index.html, style.css, app.js | Search, age and species filters, saved pets, forms and dashboards |
| HTTP server | server.py | Serves local assets, reads JSON, issues session cookies and controls transactions |
| Business logic | shelter.py | Validates input, checks roles, manages applications and listings |
| Database | schema.sql, SQLite | Stores users, sessions, pets, favorites and applications |
| Tests | test_app.py | Exercises the running HTTP server with isolated temporary databases |

The server creates **.pawfect-match/shelter.sqlite3** under the current user's home directory. Restarting the server preserves data. The project contains all fonts and images, so after Python is installed the app can run offline.

### API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /api/state | Return available pets and information visible to the session |
| POST | /api/register, /api/login, /api/logout | Manage adopter accounts and sessions |
| POST | /api/demo | Open one of the two fixed classroom profiles |
| POST | /api/favorite, /api/apply | Save or unsave a pet, or file an adoption request |
| POST | /api/decision | Withdraw one's own pending request or record a staff decision |
| POST | /api/pet, /api/archive, /api/restore | Create, update, hide or restore listings as staff |

The browser sends JSON and the X-Pawfect header on writes. The server uses parameterized SQL, salted PBKDF2 password hashes and eight-hour HttpOnly session cookies. Each user can have one pending application per pet. Approval marks the pet adopted, clears its favorites and declines competing pending requests in a single transaction. A unique index prevents two approved requests for the same pet. Staff must resolve pending requests before archiving a listing. Archiving preserves history.

### Tests

Run the following command in the project folder. On macOS or Linux substitute **python3** for **py -3**.

~~~powershell
py -3 -m unittest -v
~~~

The six tests cover account permissions, saved pets after restart, input validation and history, competing approvals, listing management and static file access. They use temporary databases and leave classroom records alone.

### Limits and credits

This is a local classroom demonstration. Anyone using it can open the sample staff profile. Use fictional data only and keep the server on localhost. A public service would need staff provisioning, removal of demo access, HTTPS and a production server. Listings use a fixed gallery of nine AI-generated pet portraits. All listings and sample accounts are fictional. DM Sans and Fraunces are bundled with their SIL Open Font License files in public/assets.
