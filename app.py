import os
import sys
import argparse
import logging
import random
import socket
from pathlib import Path
from flask import Flask, jsonify, send_from_directory, request, Blueprint, current_app
from werkzeug.exceptions import HTTPException

# Load environment variables from .env if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

def create_app() -> Flask:
    """
    Application factory to create and configure the Flask app instance.
    Registers blueprints and core routes.
    """
    app = Flask(__name__)

    # Security: Load secret keys and config from environment variables
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', os.urandom(24))

    # Register blueprints for modular route handling
    register_blueprints(app)

    # Register core backend routes
    register_core_routes(app)

    # Register error handlers
    register_error_handlers(app)

    return app


def register_blueprints(app: Flask) -> None:
    """
    Register blueprints for landing, dashboard, ride details, and settings pages.
    Blueprints are isolated modules for route grouping.
    """
    # Landing page blueprint
    landing_bp = Blueprint('landing', __name__, url_prefix='/landing')

    @landing_bp.route('/')
    def landing_index():
        return jsonify({"message": "Welcome to the Carpool App Landing Page"}), 200

    # Dashboard blueprint
    dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

    @dashboard_bp.route('/')
    def dashboard_index():
        return jsonify({"message": "Dashboard overview"}), 200

    # Ride details blueprint
    ride_bp = Blueprint('ride', __name__, url_prefix='/ride')

    @ride_bp.route('/<ride_id>')
    def ride_details(ride_id):
        # Placeholder: In real app, fetch ride details from DB
        return jsonify({"ride_id": ride_id, "details": "Ride details placeholder"}), 200

    # Settings blueprint
    settings_bp = Blueprint('settings', __name__, url_prefix='/settings')

    @settings_bp.route('/')
    def settings_index():
        return jsonify({"message": "User settings page"}), 200

    # Register all blueprints
    app.register_blueprint(landing_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(ride_bp)
    app.register_blueprint(settings_bp)


def register_core_routes(app: Flask) -> None:
    """
    Register core backend routes including authentication, ride management, and admin panel.
    """

    @app.route('/')
    def serve_smoke_test():
        """
        Serve the smoke-test HTML file at root to verify UI rendering.
        """
        base_dir = Path(__file__).resolve().parent
        try:
            return send_from_directory(base_dir, 'test_index.html')
        except Exception as e:
            logger.error(f"Failed to serve smoke-test HTML: {e}")
            return "Smoke test page not found", 404

    @app.route('/api/health', methods=['GET'])
    def health_check():
        """
        Health check endpoint for automated monitoring.
        """
        return jsonify({"status": "ok"}), 200

    # Authentication routes
    auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

    @auth_bp.route('/register', methods=['POST'])
    def register_user():
        """
        Register a new user with email and password.
        """
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({"error": "Invalid JSON payload"}), 400

        email = data.get('email')
        password = data.get('password')
        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        # Placeholder: Implement user creation logic with secure password hashing
        # For demonstration, assume user is created successfully
        logger.info(f"User registration requested for email: {email}")
        return jsonify({"message": "User registered successfully"}), 201

    @auth_bp.route('/login', methods=['POST'])
    def login_user():
        """
        Authenticate user and issue session/token.
        """
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({"error": "Invalid JSON payload"}), 400

        email = data.get('email')
        password = data.get('password')
        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        # Placeholder: Implement authentication logic
        # For demonstration, accept any credentials
        logger.info(f"User login attempt for email: {email}")
        return jsonify({"message": "Login successful", "token": "fake-jwt-token"}), 200

    app.register_blueprint(auth_bp)

    # Ride management routes
    rides_bp = Blueprint('rides', __name__, url_prefix='/api/rides')

    @rides_bp.route('/create', methods=['POST'])
    def create_ride():
        """
        Drivers create ride offers.
        """
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({"error": "Invalid JSON payload"}), 400

        required_fields = ['origin', 'destination', 'date', 'time', 'available_seats']
        missing_fields = [f for f in required_fields if not data.get(f)]
        if missing_fields:
            return jsonify({"error": f"Missing fields: {', '.join(missing_fields)}"}), 400

        # Optional price field
        price = data.get('price')

        # Placeholder: Save ride offer to DB
        logger.info(f"Ride created from {data['origin']} to {data['destination']} on {data['date']} at {data['time']}")
        return jsonify({"message": "Ride created successfully", "ride_id": "ride123"}), 201

    @rides_bp.route('/search', methods=['GET'])
    def search_rides():
        """
        Search available rides by origin, destination, date, and time.
        """
        origin = request.args.get('origin')
        destination = request.args.get('destination')
        date = request.args.get('date')
        time = request.args.get('time')

        # Placeholder: Query rides from DB matching criteria
        logger.info(f"Ride search requested: origin={origin}, destination={destination}, date={date}, time={time}")

        # Return dummy ride list
        rides = [
            {
                "ride_id": "ride123",
                "origin": origin or "CityA",
                "destination": destination or "CityB",
                "date": date or "2024-01-01",
                "time": time or "09:00",
                "available_seats": 3,
                "price": 10.0
            }
        ]
        return jsonify({"rides": rides}), 200

    @rides_bp.route('/<ride_id>/request', methods=['POST'])
    def request_seat(ride_id):
        """
        Rider requests a seat on a ride.
        """
        data = request.get_json(force=True, silent=True) or {}
        user_id = data.get('user_id')
        if not user_id:
            return jsonify({"error": "User ID is required to request a seat"}), 400

        # Placeholder: Save seat request to DB and notify driver
        logger.info(f"User {user_id} requested seat on ride {ride_id}")
        return jsonify({"message": "Seat request submitted"}), 200

    @rides_bp.route('/<ride_id>/requests/<request_id>/approve', methods=['POST'])
    def approve_request(ride_id, request_id):
        """
        Driver approves a seat request.
        """
        # Placeholder: Update request status in DB and notify rider
        logger.info(f"Request {request_id} on ride {ride_id} approved")
        return jsonify({"message": "Request approved"}), 200

    @rides_bp.route('/<ride_id>/requests/<request_id>/reject', methods=['POST'])
    def reject_request(ride_id, request_id):
        """
        Driver rejects a seat request.
        """
        # Placeholder: Update request status in DB and notify rider
        logger.info(f"Request {request_id} on ride {ride_id} rejected")
        return jsonify({"message": "Request rejected"}), 200

    app.register_blueprint(rides_bp)

    # Admin panel routes
    admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')

    @admin_bp.route('/users', methods=['GET'])
    def list_users():
        """
        Admin endpoint to list users.
        """
        # Placeholder: Fetch users from DB
        users = [
            {"user_id": "user1", "email": "user1@example.com"},
            {"user_id": "user2", "email": "user2@example.com"},
        ]
        return jsonify({"users": users}), 200

    @admin_bp.route('/rides', methods=['GET'])
    def list_rides():
        """
        Admin endpoint to list rides.
        """
        # Placeholder: Fetch rides from DB
        rides = [
            {"ride_id": "ride123", "origin": "CityA", "destination": "CityB"},
            {"ride_id": "ride456", "origin": "CityC", "destination": "CityD"},
        ]
        return jsonify({"rides": rides}), 200

    app.register_blueprint(admin_bp)


def register_error_handlers(app: Flask) -> None:
    """
    Register global error handlers for common HTTP errors and unexpected exceptions.
    """

    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        response = e.get_response()
        response.data = jsonify({
            "error": e.name,
            "description": e.description,
            "code": e.code
        }).data
        response.content_type = "application/json"
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(e):
        logger.exception("Unexpected error occurred")
        return jsonify({"error": "Internal Server Error"}), 500


def find_free_port() -> int:
    """
    Find a free port on localhost by binding to port 0.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]


def parse_cli_args():
    """
    Parse command line arguments for host and port.
    """
    parser = argparse.ArgumentParser(description="Run the Carpool Flask server.")
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Host to listen on (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, help='Port to listen on (default: env PREVIEW_SERVER_PORT or PORT or random)')
    args = parser.parse_args()
    return args.host, args.port


app = create_app()


if __name__ == "__main__":
    host_arg, port_arg = parse_cli_args()

    # Determine port precedence: CLI arg > PREVIEW_SERVER_PORT > PORT > random free port
    port_env = os.environ.get('PREVIEW_SERVER_PORT') or os.environ.get('PORT')
    try:
        port_env_int = int(port_env) if port_env else None
    except ValueError:
        logger.warning(f"Invalid port environment variable value: {port_env}")
        port_env_int = None

    port = port_arg or port_env_int or find_free_port()
    host = host_arg

    logger.info(f"Starting Carpool Flask server on {host}:{port}")
    # Run with debug=False to avoid multiprocessing semaphore leaks
    app.run(host=host, port=port, debug=False)