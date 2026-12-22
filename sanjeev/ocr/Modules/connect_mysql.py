
import mysql.connector

try:
    connection = mysql.connector.connect(
        host="database-1.c7ygkgwmo4vd.ap-southeast-2.rds.amazonaws.com",
        user="admin",
        password="6hckXFRdaG4RELi",
        database="heart_disease",
        port=3306
    )

    if connection.is_connected():
        print("Successfully connected to AWS RDS MySQL!")
        cursor = connection.cursor()

        #Create body_details table
        #cursor.execute("""CREATE TABLE IF NOT EXISTS body_details(body_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,age INT,height_cm REAL,weight_kg REAL ,bmi float ,create_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        #cursor.execute("""CREATE TABLE IF NOT EXISTS body_measurements (body_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,age INT,height_cm REAL,weight_kg REAL ,bmi REAL ,create_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS bone_mineral_tests(bone_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT, bone_density REAL, calcium REAl, phosphorus REAL,alkaline_phosphatase REAL,vitamin_d REAL, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        #cursor.execute("""CREATE TABLE IF NOT EXISTS coagulation_tests(coagulation_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,pt REAL,inr REAL,aptt REAL,d_dimer REAL, fibrinogen REAL, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        #cursor.execute("""CREATE TABLE IF NOT EXISTS ecg_results(ecg_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,rhythm TEXT,heart_rate REAL,pr_interval REAL,qrs_duration REAL,qt_interval REAL,st_changes TEXT, intepretation TEXT, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        #cursor.execute("""CREATE TABLE IF NOT EXISTS patient_symptoms(symptom_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,chest_pain TEXT,breathlessness TEXT, fatique TEXT, dizziness TEXT, sweating TEXT, nausea TEXT, symptom_description TEXT, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        #cursor.execute("""CREATE TABLE IF NOT EXISTS electrolyte_tests(electrolyte_id INT AUTO_INCREMENT PRIMARY KEY,report_id INT,sodium REAL,potassium REAL,chloride REAL,calcium REAL,magnesium REAL,phosphate REAL, FOREIGN KEY (report_id) REFERENCES medical_reports(report_id))""")
        connection.commit()

        print("bone_mineral_tests table created successfully!")

        # Check table structure
        cursor.execute("DESCRIBE bone_mineral_tests")
        for column in cursor.fetchall():
            print(column)

except mysql.connector.Error as e:
    print("Connection Error:", e)

finally:
    if 'connection' in locals() and connection.is_connected():
        cursor.close()
        connection.close()
        print("Connection closed.")
