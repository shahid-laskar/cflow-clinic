"""
ClinicFlow — Development Seed Script

Creates one of everything needed to run the system:
  1 Clinic  (City Care Clinic, Pune)
  4 Users   (admin, doctor, staff, patient)
  1 Doctor  (Dr. Rahul Mehta, General Physician)
  3 Services
  1 Weekly schedule (Mon-Sat, two blocks per day)

Run: python scripts/seed.py   OR: make seed
Idempotent — safe to run multiple times.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def seed():
    from app.core.database import SyncSessionLocal
    from app.core.security import hash_password
    from app.models.user import User, UserRole
    from app.models.clinic import Clinic
    from app.models.doctor import Doctor, DoctorSchedule
    from app.models.patient import Service
    import datetime

    with SyncSessionLocal() as db:
        # Clinic
        clinic = db.query(Clinic).filter_by(slug='city-care').first()
        if not clinic:
            clinic = Clinic(
                name='City Care Clinic', slug='city-care',
                address_line1='123 MG Road', city='Pune',
                state='Maharashtra', pincode='411001',
                phone='9876543210', email='clinic@citycare.in',
                timezone='Asia/Kolkata', booking_advance_days=30, cancellation_hours=2,
            )
            db.add(clinic); db.flush()
            print(f'  Created clinic: {clinic.name}')
        else:
            print(f'  Clinic exists: {clinic.name}')

        # Users
        roles_data = [
            ('admin@clinicflow.in',   'Admin User',   UserRole.ADMIN,   '9000000001'),
            ('doctor@clinicflow.in',  'Rahul Mehta',  UserRole.DOCTOR,  '9000000002'),
            ('staff@clinicflow.in',   'Priya Nair',   UserRole.STAFF,   '9000000003'),
            ('patient@clinicflow.in', 'Amit Kumar',   UserRole.PATIENT, '9000000004'),
        ]
        users = {}
        for email, name, role, phone in roles_data:
            u = db.query(User).filter_by(email=email).first()
            if not u:
                u = User(email=email, full_name=name, role=role, phone=phone,
                         hashed_password=hash_password('Test1234!'),
                         is_active=True, email_verified=True)
                db.add(u); db.flush()
                print(f'  Created user: {email} ({role.value})')
            else:
                print(f'  User exists: {email}')
            users[role] = u

        # Doctor profile + schedule
        doc_user = users[UserRole.DOCTOR]
        doctor = db.query(Doctor).filter_by(user_id=doc_user.id).first()
        if not doctor:
            doctor = Doctor(
                user_id=doc_user.id, clinic_id=clinic.id,
                specialization='General Physician',
                qualifications=['MBBS', 'MD (General Medicine)'],
                experience_years=12, consultation_fee=500.0,
                followup_fee=300.0, slot_duration_minutes=15,
            )
            db.add(doctor); db.flush()
            for day in range(6):
                for (sh, sm), (eh, em) in [((9,0),(13,0)), ((15,0),(18,0))]:
                    db.add(DoctorSchedule(
                        doctor_id=doctor.id, day_of_week=day,
                        start_time=datetime.time(sh, sm),
                        end_time=datetime.time(eh, em),
                    ))
            db.flush()
            print(f'  Created doctor + schedule')

        # Services
        for name, dur, fee, desc in [
            ('New Consultation', 30, 500.0,  'First visit — full history and examination'),
            ('Follow-up Visit',  15, 300.0,  'Review of existing condition'),
            ('Health Checkup',   60, 2000.0, 'Annual comprehensive examination'),
        ]:
            if not db.query(Service).filter_by(clinic_id=clinic.id, name=name).first():
                db.add(Service(clinic_id=clinic.id, name=name,
                               duration_minutes=dur, fee=fee, description=desc))
                print(f'  Created service: {name}')

        db.commit()

    print()
    print('Seed complete. Login credentials (password: Test1234!):')
    for email, _, role, _ in roles_data:
        print(f'  {email:<30} {role.value}')

if __name__ == '__main__':
    seed()
