# Virtual Ward – User Manual

Virtual Ward (Beds2Bytes) is a simulated hospital ward for practising patient care.
A teacher prepares a **patient case** and starts a **simulation** of it. Students open
the simulation and follow the patient on a monitoring dashboard: vital signs, ECG,
patient information, lab results and images. They document their observations in a
journal for their own profession. During the session the teacher can change the
patient's vital signs, and everyone in the simulation sees the change within a few seconds.

This manual has a part for students and a part for teachers.

## Contents

- [Key terms](#key-terms)
- [Getting started](#getting-started)
- [For students](#for-students)
  - [Joining a simulation](#joining-a-simulation)
  - [The patient dashboard](#the-patient-dashboard)
  - [Writing in the journal](#writing-in-the-journal)
- [For teachers](#for-teachers)
  - [Creating a case](#creating-a-case)
  - [Editing or deleting a case](#editing-or-deleting-a-case)
  - [Creating a simulation](#creating-a-simulation)
  - [Editing or deleting a simulation](#editing-or-deleting-a-simulation)
  - [Running a session](#running-a-session)
  - [Starting a new run](#starting-a-new-run)
  - [Adding images](#adding-images)
  - [Giving someone teacher rights](#giving-someone-teacher-rights)
- [Questions and problems](#questions-and-problems)

---

## Key terms

| Term | Meaning |
|---|---|
| **Case** | A patient scenario: who the patient is, diagnosis, current status, medication, lab results, learning goals and starting vital signs. A case can be reused for many simulations |
| **Simulation** | A session built on a case, which students open. It has a name and a passphrase |
| **Run** | One session of a simulation with one student group. A teacher starts a new run for the next group |
| **Passphrase** | The password students need the first time they open a simulation. The teacher gives it to the group |
| **Dashboard** | The patient monitor view of a simulation |
| **Journal** | The notes area on the dashboard, with a separate journal for nurses, physiotherapists and occupational therapists |

There are two roles:

| Role | What they can do |
|---|---|
| **Student** | Opens simulations with the passphrase, follows the patient and writes in the journals |
| **Teacher** | Everything a student can, plus creating and managing cases and simulations, changing vital signs, starting new runs and adding images |

---

## Getting started

Open the app at **https://cgi.arcada.fi/~bistromd/b2b/** and sign in with your school
account (single sign-on). There is no separate account or password for the app.

You arrive at the **Simulations** list. Under the title it says who you are logged in as,
and "(teacher)" if you have teacher rights.

If you are away for a long time, the school login may expire. The app then takes you
through the school sign-in again automatically.

---

## For students

### Joining a simulation

The **Simulations** page lists all active simulations, with the name of the case under
each simulation's name.

1. Click the simulation your teacher told you to open.
2. The first time, a box asks for the **passphrase**. Type the passphrase your teacher gave you and
   press **Enter** or click **Join**.
   - "Wrong passphrase" means it doesn't match; check the spelling (capitals matter).
3. The patient dashboard opens.

You only need the passphrase once per simulation. After that, clicking the simulation
opens it directly. The **Simulations** button on the dashboard takes you back to the list.

If the list says **"No simulations yet"**, your teacher hasn't started one yet.

### The patient dashboard

**Vital signs** (right and bottom of the screen)

| Panel | Meaning | Unit |
|---|---|---|
| **EKG** | Live ECG curve. Its speed follows the heart rate | – |
| **HR** | Heart rate | beats/min |
| **SpO₂** | Oxygen saturation | % |
| **NIBP** | Blood pressure, systolic / diastolic | mmHg |
| **fP-Gluk** | Plasma glucose | mmol/L |
| **Temp** | Body temperature | °C |

The values start from the patient's situation at the start of the case. **Your teacher
can change them at any time** during the session, and the new value appears on your
screen within about 5 seconds. Watch for changes and react to them the way you would on a
real ward. Students can't change the values themselves.

**Icons** (top right of the journal)

| Icon | Opens |
|---|---|
| 👤 **Patient** | Patient information: name, ID, diagnosis and a summary of the patient |
| 📄 **Report** | The patient report: current status / anamnesis, medication list, lab samples and learning goals |
| 🖼️ **Pictures** | Images your teacher has added, such as wound photos or X-rays. Use the arrows to browse; click an image to enlarge it |
| 📞 **Call** | Starts Microsoft Teams, for example to "call the doctor" as part of the exercise |

Close a window with the **X** in its corner or the **Esc** key.

> The patient summary shows a notice that AI can make mistakes. Teachers may have
> written the summary with the help of AI, so check it against the other patient
> information.

### Writing in the journal

The journal is the large text area on the dashboard.

1. Choose your profession from the drop-down: **Nurse**, **Physiotherapist** or
   **Occupational therapist**. Each has its own journal, pre-filled with a template
   to complete.
2. **Click in the journal to start writing.** Only one person at a time can write in each
   journal; clicking reserves it for you.
3. Write your observations and actions. Your text is **saved automatically** about
   2 seconds after you stop typing; the line under the buttons says *Saving…* and then *Saved*.
4. Click **Set timestamp** to insert the current time (for example `· 10:42:05 - `) at the
   cursor, so each entry is timed.
5. **Click outside the journal when you're done**, so someone else can write in it.

**Open material** opens reference material for the chosen profession in a new tab.

**Sharing the journal.** Everyone in the simulation sees the same journals. When someone
else is writing in the journal you have open, the line under the buttons says
**"<name> is editing"** and you can read along, but not type. Their text appears on your
screen every few seconds. When they click outside the journal, you can click in and continue.
If someone leaves without clicking out (closes the laptop, loses the connection), the
journal is free again after at most 15 seconds.

**Saved for the whole run.** The journals and vital signs are kept while the run lasts.
If you reload the page or lose the connection, you come back to the same patient and the
same text. When the teacher starts a **new run** for the next group, everything goes back to
the start. If you need to hand in your notes, copy the text somewhere else before the
session ends.

---

## For teachers

As a teacher you see extra buttons on the Simulations page: **Create simulation**, and
**Edit** and **Delete** on each simulation. The work goes in two steps:

1. Create a **case**: the patient.
2. Create a **simulation** of that case for a student group.

A case can be reused for any number of simulations, and the same simulation can be run
again with a new group by [starting a new run](#starting-a-new-run).

### Creating a case

1. On the Simulations page, click **Create simulation**. The list of cases appears.
2. Click **Create case**.
3. Fill in the form:

| Field | What to write |
|---|---|
| **Case name** | A short name for the case, e.g. "Heart failure, day 2". Required |
| **Patient name** | The patient's name as shown to students |
| **Patient ID** | The patient's identifier. **Use a made-up ID, never a real personal identity number** |
| **Medical diagnosis** | The main diagnosis |
| **Current status / anamnesis** | The situation at the start of the case: background, why the patient is here, current condition |
| **Medication list** | The patient's current medication |
| **Lab samples** | Lab results students should interpret |
| **Temp (°C)**, **Heart rate**, **Glucose (mmol/L)**, **SpO2 (%)**, **BP (systolic)**, **BP (diastolic)** | The **starting vital signs**. Every run starts from these |
| **Patient summary** | A short summary of the patient, shown in the patient information window. You can write it yourself or with an AI tool |
| **Learning goals** | What students should learn or notice, e.g. "Recognise atrial fibrillation on the ECG" |

The vital sign fields come pre-filled with example values; check every one before saving.
Line breaks in the text fields are kept on the dashboard.

4. Click **Create case** at the bottom of the form. You create the simulation in the next step.

All teachers can see and use all cases.

### Editing or deleting a case

In the case list (Simulations → **Create simulation**):

- **Edit** opens the case form with its current content. Make your changes and click
  **Save case**. Changes apply to all simulations that use the case.
- **Delete** removes the case after you confirm. **A case can't be deleted while
  simulations use it**; delete those simulations first.

### Creating a simulation

1. On the Simulations page, click **Create simulation**.
2. Click the case you want to use.
3. Give the simulation a **Simulation name**, for example "Group A – Heart failure".
4. Set the **Passphrase**. It is pre-filled with `beds2bytes`; change it so that students of
   another class can't open the wrong simulation. An empty passphrase lets anyone join.
5. Click **Create simulation**. The simulation appears in the list.

Give the students the simulation's name and passphrase.

### Editing or deleting a simulation

On the Simulations page, each simulation has two buttons:

- **Edit**: change the name or passphrase, then click **Save simulation**. Students who
  already joined keep their access, even if you change the passphrase.
- **Delete**: removes the simulation, its current run and all images added to it, after you confirm.

### Running a session

1. Open the simulation from the list. Teachers don't need the passphrase.
2. If the previous group's values and journals are still there, click
   [**Start new run**](#starting-a-new-run) first.
3. Let the students join using the passphrase.
4. **Change the vital signs** while the students work: click a value (HR, SpO₂,
   NIBP, fP-Gluk or Temp), type the new value and press **Enter** or click elsewhere. All
   students see the new value within about 5 seconds, and the ECG speed follows the heart rate.
5. Follow the students' documentation: choose a profession from the drop-down to read that
   journal. You can also write in a journal yourself, the same way as students.

Tips:

- **Plan the changes beforehand**, e.g. "after 10 minutes, HR 118 → 145 and SpO₂ 95 → 89".
- Changed values are kept for the whole run, also when someone reloads the dashboard.

### Starting a new run

When the next student group starts, click **Start new run** on the dashboard and confirm.
For everyone in the simulation, the vital signs go back to the case's starting values and
the journals back to their templates. Anything written in the previous run is gone, so make
sure students have copied what they need first.

### Adding images

1. On the dashboard, click the 🖼️ **Pictures** icon.
2. Under **Upload an image**, choose a file and click **Upload**.
3. The image appears in the gallery for everyone in the simulation.

Allowed formats: **PNG, JPG, GIF and WebP**. Images belong to the simulation (not to a
run) and are deleted when the simulation is deleted.

Only use images you have the right to use, and never real patient images that could
identify a person.

### Giving someone teacher rights

Teacher rights are set by the app's administrator, who adds the person's school username
to the teacher list on the server. Ask the administrator; the change applies the next
time the person loads a page.

---

## Questions and problems

**I clicked a simulation and nothing happened, or I was sent back to the list.**
You haven't joined it yet, or the passphrase box was closed. Click the simulation again
and enter the passphrase.

**"Wrong passphrase"**
Check the spelling; capitals and spaces matter. Ask your teacher if the passphrase has been changed.

**I can't type in the journal.**
Someone else is writing in it; the line under the buttons shows who. Wait until they click
out of it (or at most 15 seconds after they leave), then click in the journal again. Or
check that you have chosen your own profession in the drop-down.

**"Connection lost, retrying…"**
The app can't reach the server. It keeps trying; what you type is saved once the
connection is back. If the connection is gone for longer than 15 seconds while you are
writing, someone else may take over the journal.

**"… took over the journal, your last changes were not saved"**
Your connection was gone long enough for someone else to start writing. Copy anything
missing back in after they're done.

**"A new run has started"**
The teacher started the next run: the vital signs and journals were reset.

**The vital signs suddenly changed.**
That's your teacher changing the patient's condition. React to it as you would on a ward.

**As a teacher, I can't delete a case.**
Simulations still use it. Delete those simulations first.

**I'm a teacher but I don't see the teacher buttons.**
Your username isn't on the teacher list yet. Ask the administrator.

**The image doesn't upload.**
Check that it's a PNG, JPG, GIF or WebP file. Other formats are rejected.
