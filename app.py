import click
import os
from flask import Flask, url_for
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from extentions import csrf, db, login_manager, migrate


MATATU_GALLERY = (
    {
        "filename": "matatu-stage-33.jpg",
        "title": "33-seat matatu at a main stage",
        "alt": "A colorful 33-seat Kenyan matatu waiting for passengers at a bus stage.",
        "credit": "Loise W. Macharia",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:A_33_seater_matatu_(Bus)_at_a_main_stage_in_Kenya_ready_for_passengers.jpg",
    },
    {
        "filename": "matatu-conductors.jpg",
        "title": "Matatus at the stage",
        "alt": "Passengers and conductors beside decorated Kenyan matatus at a busy stage.",
        "credit": "Loise W. Macharia",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Bus_conductors_guiding_passengers_into_a_matatu_in_Kenya.jpg",
    },
    {
        "filename": "matatu-xperia-sacco.jpg",
        "title": "Xperia Sacco colour",
        "alt": "A brightly decorated Xperia Sacco matatu photographed from behind.",
        "credit": "Lebu Ayiga",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Colorful_Xperia_Sacco_matatu_van_in_Kenya.jpg",
    },
    {
        "filename": "matatu-manyanga.jpg",
        "title": "Manyanga on the road",
        "alt": "A pink and red decorated matatu on a Kenyan city street.",
        "credit": "Scovyeli",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Matatu_Manyanga.jpg",
    },
    {
        "filename": "minibus-manyange.jpg",
        "title": "Manchester United tribute",
        "alt": "A decorated Manchester United-themed Kenyan minibus.",
        "credit": "Deeniques",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Minibus_Manyange.jpg",
    },
    {
        "filename": "matatu-voi-2022.jpg",
        "title": "Matatu near Voi",
        "alt": "A loaded Kenyan matatu photographed near Voi on the Nairobi to Mombasa route.",
        "credit": "Anon a mouse Lee",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:2022Matatu.jpg",
    },
    {
        "filename": "matatu-generic-a.jpg",
        "title": "A street-ready matatu",
        "alt": "A colorful Kenyan matatu carrying luggage on its roof.",
        "credit": "Jociku",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:A_matatu.jpg",
    },
    {
        "filename": "matatu-mombasa-colorful.jpg",
        "title": "Bold Mombasa colour",
        "alt": "A decorated matatu photographed in Mombasa, Kenya.",
        "credit": "Tmaokisa",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Colorful_Matatu_in_Mombasa.jpg",
    },
    {
        "filename": "matatu-mombasa-minibus.jpg",
        "title": "Mombasa minibus",
        "alt": "A small decorated public minibus in Mombasa, Kenya.",
        "credit": "Metroskop",
        "license": "CC BY 3.0",
        "source": "https://commons.wikimedia.org/wiki/File:MatatuMombasa.JPG",
    },
    {
        "filename": "matatu-public-02.jpg",
        "title": "Kenya's colorful public transport",
        "alt": "A colorful Kenyan matatu photographed for a public transport feature.",
        "credit": "Francis Akuka for the Wikimedia Foundation",
        "license": "CC0",
        "source": "https://commons.wikimedia.org/wiki/File:Matatu_02.jpg",
    },
    {
        "filename": "matwana-sound-system.jpg",
        "title": "Music and style on board",
        "alt": "A view inside a matatu with a DJ sound system.",
        "credit": "Mikenautomobile",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_01.jpg",
    },
    {
        "filename": "matwana-pink-sacco.jpg",
        "title": "Pink matatu in the city",
        "alt": "A pink Kenyan matatu decorated with portraits and bright lettering.",
        "credit": "Mikenautomobile",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_02.jpg",
    },
    {
        "filename": "matwana-blue-bus.jpg",
        "title": "Blue matatu profile",
        "alt": "A blue Kenyan matatu with detailed exterior artwork.",
        "credit": "Mikenautomobile",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_04.jpg",
    },
    {
        "filename": "matwana-green-bus.jpg",
        "title": "Green matatu artwork",
        "alt": "A Kenyan matatu with colorful green artwork viewed from the rear.",
        "credit": "Mikenautomobile",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_05.jpg",
    },
    {
        "filename": "matwana-red-bus.jpg",
        "title": "Red matatu on the street",
        "alt": "A red decorated Kenyan matatu in city traffic.",
        "credit": "Mikenautomobile",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:MATATU_MATWANA_CULTURE_KENYA_06.jpg",
    },
    {
        "filename": "matatu-kiambu-road.jpg",
        "title": "Matatu on Kiambu Road",
        "alt": "A brightly painted matatu on Kiambu Road outside Nairobi.",
        "credit": "Daniel Case",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Matatu_on_road_outside_Nairobi,_KE.jpg",
    },
    {
        "filename": "matatu-embakasi-terminal.jpg",
        "title": "Embakasi matatu terminus",
        "alt": "A busy matatu pickup terminus in Embakasi, Nairobi.",
        "credit": "Deeniques",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Matatu_Terminus.jpg",
    },
    {
        "filename": "matatu-embassava.jpg",
        "title": "Embassava matatu",
        "alt": "An Embassava matatu, a public transport option for Embakasi residents.",
        "credit": "Trevor Bake",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:One_Way_root_From_Embakasi.jpg",
    },
    {
        "filename": "matatu-sparxx-profile-01.jpg",
        "title": "Ongataline Sparxx, profile view",
        "alt": "A decorated Ongataline Sparxx matatu photographed in profile.",
        "credit": "Lebu Ayiga",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Profile_view_of_the_Ongataline_Sparxx_matatu_01.jpg",
    },
    {
        "filename": "matatu-sparxx-profile-02.jpg",
        "title": "Ongataline Sparxx, front profile",
        "alt": "The front and side of a decorated Ongataline Sparxx matatu.",
        "credit": "Lebu Ayiga",
        "license": "CC BY-SA 4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Profile_view_of_the_Ongataline_Sparxx_matatu_02.jpg",
    },
)


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object("config.Config")

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    app.config.setdefault(
        "BUS_UPLOAD_FOLDER",
        os.path.join(app.instance_path, "bus-images"),
    )
    app.config.setdefault(
        "PRIVATE_UPLOAD_FOLDER",
        os.path.join(app.instance_path, "private-uploads"),
    )

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    @app.context_processor
    def inject_template_globals():
        from datetime import datetime, timezone

        def sample_bus_image(bus_id):
            image = MATATU_GALLERY[bus_id % len(MATATU_GALLERY)]
            return url_for("static", filename=f"images/{image['filename']}")

        unread_notification_count = 0
        if current_user.is_authenticated:
            from models.notification import Notification

            unread_notification_count = (
                db.session.query(func.count(Notification.id))
                .filter(
                    Notification.user_id == current_user.id,
                    Notification.read_at.is_(None),
                )
                .scalar()
                or 0
            )

        return {
            "current_year": datetime.now(timezone.utc).year,
            "matatu_gallery": MATATU_GALLERY,
            "sample_bus_image": sample_bus_image,
            "unread_notification_count": unread_notification_count,
        }

    from models import (
        Booking,
        Bus,
        Operator,
        Passenger,
        Payment,
        Route,
        Seat,
        SeatAvailability,
        Ticket,
        Trip,
        User,
    )

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        print("Database initialized.")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        from demo_models import seed_demo_data

        print(seed_demo_data(app))

    @app.cli.command("add-demo-trips")
    def add_demo_trips_command():
        """Add reusable sample buses and departures without resetting the database."""
        from demo_models import add_demo_trips

        try:
            click.echo(add_demo_trips(app))
        except RuntimeError as error:
            db.session.rollback()
            raise click.ClickException(str(error)) from error

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True, help="Login username for the platform administrator.")
    @click.option("--email", prompt=True, help="Email address for the platform administrator.")
    def create_admin_command(username, email):
        """Create the first platform administrator using a securely prompted password."""
        from models import User

        username = username.strip()
        email = email.strip().lower()
        if not username or len(username) > 80:
            raise click.ClickException("Username must contain 1 to 80 characters.")
        if not email or len(email) > 120 or "@" not in email:
            raise click.ClickException("Enter a valid email address (maximum 120 characters).")
        if User.query.filter_by(role="admin").first():
            raise click.ClickException(
                "A platform administrator already exists. This bootstrap command only creates the first admin."
            )
        if User.query.filter(
            (func.lower(User.username) == username.lower())
            | (func.lower(User.email) == email)
        ).first():
            raise click.ClickException("That username or email address is already in use.")

        password = click.prompt(
            "Admin password (minimum 12 characters)",
            hide_input=True,
            confirmation_prompt=True,
        )
        if len(password) < 12:
            raise click.ClickException("Admin passwords must be at least 12 characters.")

        admin = User(username=username, email=email, role="admin")
        admin.set_password(password)
        db.session.add(admin)
        try:
            db.session.commit()
        except SQLAlchemyError as error:
            db.session.rollback()
            raise click.ClickException("Could not create the administrator account.") from error
        click.echo(f"Platform administrator {username!r} created.")

    from blueprints.auth.routes import auth_bp
    from blueprints.main.routes import main_bp
    from blueprints.booking.routes import booking_bp
    from blueprints.api.routes import api_bp
    from blueprints.payments.routes import mpesa_bp
    from blueprints.operators.routes import operator_bp
    from blueprints.admin.routes import admin_bp
    from blueprints.notifications.routes import notifications_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(mpesa_bp)
    app.register_blueprint(operator_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(notifications_bp)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
