from datetime import datetime, timezone, timedelta
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
C = db.Column
STAGES = ['Applied', 'Shortlisted', 'Interview', 'Selected', 'Rejected']
BRANCHES = ['CSE', 'ISE', 'ECE', 'EEE', 'Mechanical', 'Civil', 'AI & ML']

def today():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()

class Account(db.Model):
    id = C(db.Integer, primary_key=True)
    name = C(db.String(100), nullable=False)
    email = C(db.String(254), unique=True, nullable=False)
    password = C(db.String(255), nullable=False)
    role = C(db.String(16), nullable=False)
    active = C(db.Boolean, default=True, nullable=False)
    approved = C(db.Boolean, default=False, nullable=False)
    version = C(db.Integer, default=1, nullable=False)
    usn = C(db.String(24), unique=True)
    branch = C(db.String(32))
    cgpa = C(db.Numeric(4,2))
    bio = C(db.Text, default='')

class Drive(db.Model):
    id = C(db.Integer, primary_key=True)
    owner = C(db.Integer, db.ForeignKey('account.id'), nullable=False, index=True)
    company = db.relationship(Account)
    title = C(db.String(100), nullable=False)
    city = C(db.String(100), nullable=False)
    salary = C(db.Numeric(7,2), nullable=False)
    minimum = C(db.Numeric(4,2), nullable=False)
    branch = C(db.String(32), nullable=False)
    deadline = C(db.Date, nullable=False)
    description = C(db.Text, nullable=False)
    enabled = C(db.Boolean, default=True, nullable=False)

    @property
    def opened(self):
        return self.enabled and self.deadline >= today() and self.company.active

    def eligible(self, user):
        return (self.opened and user.role == 'Student' and user.approved
                and user.cgpa >= self.minimum and self.branch in ('All', user.branch))

class Application(db.Model):
    id = C(db.Integer, primary_key=True)
    applicant = C(db.Integer, db.ForeignKey('account.id'), nullable=False)
    student = db.relationship(Account)
    drive_id = C(db.Integer, db.ForeignKey('drive.id'), nullable=False, index=True)
    drive = db.relationship(Drive)
    status = C(db.String(20), default='Applied', nullable=False)
    submitted = C(db.Date, default=today, nullable=False)
    __table_args__ = (db.UniqueConstraint('applicant','drive_id',name='one_application'),)

class Notice(db.Model):
    id = C(db.Integer, primary_key=True)
    body = C(db.Text, nullable=False)
    posted = C(db.Date, default=today, nullable=False)
