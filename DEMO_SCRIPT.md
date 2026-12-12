# Demo video script (about 3 minutes)

**Setup:** run `run.bat` and let the replay run for about 30 seconds so the chart fills. Record at 1920×1080 with the browser at 100% zoom.

---

**1. Problem (0:00–0:25)**, on the dashboard.
> "Effluent from industries is checked by lab tests for COD and BOD. Results take days, and samples are taken only occasionally. Between tests, an outlet can discharge above its consent limit and nobody knows. EffluentWatch closes that gap."

**2. What is on screen (0:25–1:00).** Point at the blue banner, then an outlet card.
> "This is a replay of real, lab-verified records from a wastewater plant. These are days the AI was never trained on. For each outlet, the AI estimates COD and BOD from three cheap sensors: pH, conductivity and suspended solids. Here is the estimate, with its range. And here, for comparison, is what the lab actually measured that day. The model never sees the lab value."

**3. A real breach (1:00–1:30).** Point at Outlet C.
> "Outlet C is releasing partially treated water. The AI says BOD is above the 30 mg/L CPCB limit with high confidence, and it says why, in plain language. The lab confirms it."

**4. Simulated discharge (1:30–2:10).** Choose Outlet A, click **Simulate discharge**.
> "Now we simulate an illegal discharge on Outlet A. The system marks it clearly as simulated. Within one reading, the outlet turns critical. pH is out of range, estimated COD and BOD are above limits, and the pattern is unlike anything in normal operation. This is the signal for an inspector to collect a sample now, not next month."

Point at the alert log and the purple marker on the chart.

**5. Evidence (2:10–2:45).** Open the **Model & validation** tab.
> "Every number here is produced by the training script. Nothing is typed by hand. On unseen months, COD error is 45 mg/L against 123 for a naive guess. From the sensors alone it correctly flags 84% of COD breaches and 97% of BOD breaches. False alarms on normal days are 0.3%. We also state the limits: it was trained on one municipal plant, so a Tamil Nadu pilot would recalibrate it on local outlets."

**6. Close (2:45–3:00).** Click **Export compliance log**.
> "Every reading, estimate and decision is exported for audit. EffluentWatch helps the board decide where and when to sample. It supports laboratory testing; it does not replace it."
