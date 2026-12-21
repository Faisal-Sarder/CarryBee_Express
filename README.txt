CarryBee Express Ltd. — Data Analyst Technical Assessment

FINAL DELIVERABLES
- Final_Assessment_Report.pdf — 34 pages, with selectable SQL, calculation assumptions, recorded PostgreSQL results, dashboard overview, public Looker Studio screenshot and local dashboard captures and full SQL result tables.
- SQL_Queries/Q1.sql through Q6.sql — individual PostgreSQL queries.
- SQL_Queries/Complete_Assessment_Queries.sql — all six preserved queries.
- Dashboard_Screenshots/ — captured dashboard routes and current responsive viewport images (390, 768, 1024, 1366, 1440 and 1920px).
- dashboard-source/ — current local dashboard source, including the latest sidebar push layout rule.
- analysis-import/ — source-derived CSV exports; analysis_schema.sql and import_analysis.psql — PostgreSQL setup.
- assessment.sql, ALL_SIX_VERIFIED_QUERIES.sql, ASSUMPTIONS_AND_VERIFICATION.md — original SQL and verification record.

RECORDED POSTGRESQL RESULTS
PostgreSQL 16.11 verification: 700 orders, 4,052 order logs, 180 customers, 48 delivery men. Q1: 67.57% delivery success, 28.55% average daily return ratio, 282 SLA breaches. Q2: 23 customers. Q3: 66 customers. Q4: 36 ranked rider-city rows. Q5: 32 riders. Q6: 111 City Change cases, 26 ultimately returned. These results are preserved from the prior successful query execution.

DASHBOARD ACCESS
Public Looker Studio report:
https://datastudio.google.com/reporting/48375009-8a22-4b92-a11c-efbc0f80a337/page/1taFG

Live dashboard (Vercel):
https://carrybee-express-dashboard.vercel.app/
Public report reviewed on 19 December 2026. It includes total orders (700), delivered (473), returned (188), other (39), delivery success rate (67.6%), SLA breaches (282), breach rate (40.29%), City Performance, Rider Performance and Order status mix.

SCREENSHOT NOTE
Viewport screenshots were captured from the current dashboard source in an isolated browser preview using a copy of the 700-order SQLite data. The original project database was not modified. At 390, 768, 1024, 1366, 1440 and 1920px, no card overlap or horizontal overflow was detected. The expanded sidebar state was also checked at 1366px; the top-bar sizing was adjusted to prevent overflow.

REPRODUCE SQL RESULTS
Run from this submission folder in a new PostgreSQL database. The import clears the four assessment tables in that database.

createdb carrybee_assessment
psql -d carrybee_assessment -v ON_ERROR_STOP=1 -f analysis_schema.sql
psql -d carrybee_assessment -v ON_ERROR_STOP=1 -f import_analysis.psql
psql -d carrybee_assessment -v ON_ERROR_STOP=1 -f assessment.sql

SQL_Results/ contains the full Q4, Q5 and Q6 results from PostgreSQL. Q5 return ratios are fractions. Q6 SLA values t and f mean true and false. The PDF includes the same result tables in its appendix.

RUN THE LOCAL DASHBOARD
Install Python 3 first. No additional Python packages are required.

OPTION 1 — VS CODE
Open the extracted CarryBee_Express project folder in VS Code using File > Open Folder.
Choose Terminal > New Terminal. The terminal normally opens in the project folder.
Run the following commands in that terminal.

Mac
cd dashboard-source
python3 server.py

Windows (PowerShell)
cd dashboard-source
py -3 server.py

OPTION 2 — TERMINAL WITHOUT VS CODE
Open a terminal in the extracted project folder, then use the commands above.

Windows
In File Explorer, open the CarryBee_Express project folder. Click the address bar,
type powershell and press Enter. Then run
cd dashboard-source
py -3 server.py

Mac
Open Terminal. Type cd followed by a space, then drag the dashboard-source folder
from Finder into Terminal. Press Enter, then run
python3 server.py

If you prefer to type the path yourself, replace the example with your own
extracted folder path and run the appropriate command after changing folders.

Mac
cd "/path/to/CarryBee_Express/dashboard-source"
python3 server.py

Windows (PowerShell)
cd "C:\path\to\CarryBee_Express\dashboard-source"
py -3 server.py

Open http://127.0.0.1:4173 in your browser. If prompted, create the local admin account.
Keep the terminal open while using the dashboard. Press Ctrl+C to stop the server.

PUBLIC COPY
Customer names and address area/zone fields in analysis-import/customers.csv are anonymized. City values are retained for Q3. Local SQLite databases are generated when the dashboard starts.
