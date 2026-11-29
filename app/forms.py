from flask_wtf import FlaskForm
from wtforms import (
    DecimalField,
    HiddenField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    NumberRange,
    EqualTo,
)

from app.workflow import STATUS_LABELS

CATEGORIES = [
    ("computers", "Computers and laptops"),
    ("phones", "Phones and tablets"),
    ("appliances", "Home appliances"),
    ("batteries", "Batteries and chargers"),
    ("televisions", "Televisions and monitors"),
    ("other", "Other electronic waste"),
]


class RegistrationForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(max=100)])
    email = StringField(
        "Email address", validators=[DataRequired(), Email(), Length(max=254)]
    )
    password = PasswordField(
        "Password", validators=[DataRequired(), Length(min=12, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    email = StringField(
        "Email address", validators=[DataRequired(), Email(), Length(max=254)]
    )
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")


class PasswordResetRequestForm(FlaskForm):
    email = StringField(
        "Email address", validators=[DataRequired(), Email(), Length(max=254)]
    )
    submit = SubmitField("Send reset instructions")


class PasswordResetForm(FlaskForm):
    token = HiddenField(validators=[DataRequired()])
    password = PasswordField(
        "New password", validators=[DataRequired(), Length(min=12, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Set new password")


class CollectionRequestForm(FlaskForm):
    category = SelectField("E-waste category", choices=CATEGORIES, validators=[DataRequired()])
    quantity_kg = DecimalField(
        "Estimated quantity (kg)",
        places=2,
        validators=[DataRequired(), NumberRange(min=0.01, max=10000)],
    )
    pickup_address = TextAreaField(
        "Pickup address", validators=[DataRequired(), Length(max=500)]
    )
    notes = TextAreaField("Additional notes", validators=[Length(max=1000)])
    submit = SubmitField("Submit collection request")


class StatusForm(FlaskForm):
    status = SelectField(
        "Next status",
        choices=list(STATUS_LABELS.items()),
        validators=[DataRequired()],
    )
    submit = SubmitField("Update status")


class DecisionForm(FlaskForm):
    pass


class CollectorAssignmentForm(FlaskForm):
    collector_id = SelectField(
        "Collection team member",
        coerce=int,
        validators=[DataRequired()],
    )
    submit = SubmitField("Assign request")
