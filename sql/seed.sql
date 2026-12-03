-- Beds2Bytes v2 demo data: one heart-condition case and an active simulation for it.
-- Import after schema.sql:  mariadb -u <user> -p <dbname> < seed.sql
-- The case and simulation are owned by a 'demo' user (created here if missing); every
-- teacher can edit them.
-- Students join the simulation with the passphrase "beds2bytes".

SET NAMES utf8mb4;

INSERT INTO users (username) VALUES ('demo')
  ON DUPLICATE KEY UPDATE id = LAST_INSERT_ID(id);
SET @owner = LAST_INSERT_ID();

INSERT INTO cases (user_id, case_name, patient_name, patient_id, base_values, base_problem,
                   learning_goals, start_point, ai_summary, medication_list, lab_samples)
VALUES (
  @owner,
  'Atrial fibrillation with rapid ventricular response',
  'Erik Lindqvist (fictional)',
  'P-001',
  '{"hr": 128, "spo2": 94, "nibp_high": 138, "nibp_low": 86, "gluc": 6.4, "bt": 37.0}',
  'New-onset atrial fibrillation with rapid ventricular response',
  '1. Recognise an irregularly irregular rhythm without P waves on the ECG.
2. Monitor heart rate, blood pressure and SpO2, and know which changes mean the patient is getting worse (hypotension, chest pain, dyspnoea, falling SpO2).
3. Interpret potassium, magnesium, TSH and troponin in the context of AF.
4. Understand rate control and anticoagulation, including the bleeding risk and fall-prevention nursing measures.
5. Document observations clearly and report using ISBAR.',
  '72-year-old man brought to the ER this morning with palpitations, tiredness and mild shortness of breath on exertion for about 6 hours. ECG in the ER showed atrial fibrillation with a ventricular rate of 130-140. He was given a first dose of metoprolol IV in the ER and transferred to the medical ward for monitoring. He is awake, oriented and somewhat anxious.',
  '72-year-old man with hypertension and type 2 diabetes, admitted with new-onset atrial fibrillation and rapid ventricular response (HR around 130). Hemodynamically stable but symptomatic: palpitations, fatigue, mild exertional dyspnoea. Potassium slightly low. CHA2DS2-VASc score 4 (age, hypertension, diabetes), so oral anticoagulation is indicated. Plan: rate control with beta blocker, correct electrolytes, start anticoagulation, continuous ECG and vital sign monitoring. Watch for hypotension, chest pain, signs of heart failure or stroke symptoms. Lives with his wife, independent in daily activities, walks with no aid.',
  'Home medication:
- Ramipril 5 mg x1 orally (hypertension)
- Metformin 1000 mg x2 orally (type 2 diabetes)
- Atorvastatin 20 mg x1 orally in the evening

Started on the ward:
- Metoprolol succinate 47.5 mg x1 orally (rate control)
- Apixaban 5 mg x2 orally (stroke prevention)
- Potassium chloride 1 g x3 orally (until K normal)
- If needed: metoprolol 2.5-5 mg IV slowly if HR > 140, check with physician',
  'Taken in ER, 08:15:
- Hb 138 g/L (134-167)
- Leukocytes 7.9 x10^9/L (3.4-8.2)
- CRP 4 mg/L (< 5)
- Na 139 mmol/L (137-145)
- K 3.3 mmol/L (3.5-4.8) LOW
- Mg 0.68 mmol/L (0.71-0.94) LOW
- Creatinine 92 µmol/L (60-100)
- eGFR 72 mL/min/1.73m2
- TSH 1.8 mU/L (0.4-4.0)
- Troponin T 12 ng/L (< 15)
- proBNP 640 ng/L (< 450 for age) HIGH
- P-Gluc 6.4 mmol/L
- INR 1.0

Next troponin T planned at 11:15.'
);
SET @case = LAST_INSERT_ID();

INSERT INTO simulations (user_id, case_id, name, passphrase)
VALUES (@owner, @case, 'AF – medical ward, group A', 'beds2bytes');
