import os
import logging
from sqlalchemy import (
    create_engine, Column, Integer, String, Date, Time, ForeignKey, Boolean, Float, Text, DateTime, func, Index
)
from sqlalchemy.orm import relationship, sessionmaker, scoped_session, declarative_base
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import QueuePool

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Base declarative class for ORM models
Base = declarative_base()

# Database URL from environment variables
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    logger.error("Environment variable DATABASE_URL is not set. Cannot initialize database connection.")
    raise EnvironmentError("DATABASE_URL environment variable is required but not set.")

# Create engine with connection pooling and sensible defaults
try:
    engine = create_engine(
        DATABASE_URL,
        poolclass=QueuePool,
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,
        pool_recycle=1800,
        echo=False,
        future=True,
    )
except SQLAlchemyError as e:
    logger.exception("Failed to create database engine.")
    raise e

# Scoped session factory for thread-safe sessions
SessionLocal = scoped_session(sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False))


def get_db_session():
    """
    Provide a transactional scope around a series of operations.
    Usage:
        with get_db_session() as session:
            ...
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Session rollback because of exception.")
        raise
    finally:
        session.close()


# ORM Models

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    phone_number = Column(String(20), nullable=True)
    profile_photo_url = Column(String(1024), nullable=True)
    is_driver = Column(Boolean, default=False, nullable=False)
    vehicle_make = Column(String(100), nullable=True)
    vehicle_model = Column(String(100), nullable=True)
    vehicle_year = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    rides_offered = relationship("Ride", back_populates="driver", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="rider", cascade="all, delete-orphan")
    messages_sent = relationship("Message", back_populates="sender", cascade="all, delete-orphan")
    reviews_written = relationship("Review", back_populates="author", foreign_keys="Review.author_id", cascade="all, delete-orphan")
    reviews_received = relationship("Review", back_populates="recipient", foreign_keys="Review.recipient_id", cascade="all, delete-orphan")


class Ride(Base):
    __tablename__ = "rides"
    __table_args__ = (
        Index("ix_rides_origin_destination_date_time", "origin", "destination", "date", "time"),
    )

    id = Column(Integer, primary_key=True, index=True)
    driver_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    origin = Column(String(255), nullable=False, index=True)
    destination = Column(String(255), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    time = Column(Time, nullable=False, index=True)
    available_seats = Column(Integer, nullable=False)
    price = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    driver = relationship("User", back_populates="rides_offered")
    bookings = relationship("Booking", back_populates="ride", cascade="all, delete-orphan")


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_ride_id_rider_id", "ride_id", "rider_id", unique=True),
    )

    id = Column(Integer, primary_key=True, index=True)
    ride_id = Column(Integer, ForeignKey("rides.id", ondelete="CASCADE"), nullable=False, index=True)
    rider_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    seats_requested = Column(Integer, nullable=False, default=1)
    status = Column(String(50), nullable=False, default="pending")  # pending, approved, rejected, cancelled
    requested_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    responded_at = Column(DateTime(timezone=True), nullable=True)

    ride = relationship("Ride", back_populates="bookings")
    rider = relationship("User", back_populates="bookings")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_sender_receiver_sent_at", "sender_id", "receiver_id", "sent_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    receiver_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ride_id = Column(Integer, ForeignKey("rides.id", ondelete="CASCADE"), nullable=True, index=True)
    content = Column(Text, nullable=False)
    sent_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read = Column(Boolean, default=False, nullable=False)

    sender = relationship("User", foreign_keys=[sender_id], back_populates="messages_sent")
    receiver = relationship("User", foreign_keys=[receiver_id])
    ride = relationship("Ride")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_author_recipient_ride", "author_id", "recipient_id", "ride_id", unique=True),
    )

    id = Column(Integer, primary_key=True, index=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ride_id = Column(Integer, ForeignKey("rides.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)  # 1 to 5
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    author = relationship("User", foreign_keys=[author_id], back_populates="reviews_written")
    recipient = relationship("User", foreign_keys=[recipient_id], back_populates="reviews_received")
    ride = relationship("Ride")


def init_db():
    """
    Initialize the database by creating all tables.
    This should be called once during application startup or migration.
    """
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created or verified successfully.")
    except SQLAlchemyError as e:
        logger.exception("Error occurred during database initialization.")
        raise e


# Guidance for environment variable setup (not executable code):
#
# To securely set environment variables for the database connection, use your operating system's
# environment configuration or secrets management system.
#
# Example for Linux/macOS (bash):
# export DATABASE_URL="postgresql+psycopg2://username:password@host:port/dbname"
#
# For Windows (PowerShell):
# setx DATABASE_URL "postgresql+psycopg2://username:password@host:port/dbname"
#
# Never commit credentials or secrets to version control.
#
# For local development, consider using a .env file with a library like python-dotenv (not included here)
# but ensure .env files are excluded from version control.
#
# Always validate that DATABASE_URL is set before running the application to avoid runtime failures.


# Note on error handling and data privacy:
#
# - All database operations should be wrapped in try-except blocks where used to handle SQLAlchemyError gracefully.
# - Sensitive information such as passwords must be stored hashed and never logged or exposed.
# - Relationships are defined with cascade deletes to maintain referential integrity and avoid orphaned records.
# - Use parameterized queries via ORM to prevent SQL injection.
# - Ensure HTTPS is used in production to encrypt data in transit.
# - Regularly audit and rotate credentials and secrets.
# - Comply with GDPR or other relevant regulations regarding user data storage and retention.