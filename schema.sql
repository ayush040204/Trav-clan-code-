PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id     INTEGER       PRIMARY KEY,
    customer_name   VARCHAR(50)   NOT NULL,
    segment         VARCHAR(12)   NOT NULL
                    CHECK (segment IN ('Individual','Group','Corporate')),
    signup_date     DATE          NOT NULL,
    home_city       VARCHAR(30)   NOT NULL,
    loyalty_tier    VARCHAR(10)   NOT NULL
                    CHECK (loyalty_tier IN ('None','Silver','Gold','Platinum'))   -- Footnote 7
);

CREATE TABLE properties (
    property_id     INTEGER       PRIMARY KEY,
    property_name   VARCHAR(60)   NOT NULL,
    property_city   VARCHAR(30)   NOT NULL,
    star_rating     INTEGER       NOT NULL CHECK (star_rating BETWEEN 1 AND 5),
    property_type   VARCHAR(15)   NOT NULL
                    CHECK (property_type IN ('Budget','Mid-Range','Premium','Luxury')),
    total_rooms     INTEGER       NOT NULL CHECK (total_rooms > 0),
    UNIQUE (property_name, property_city)                                         -- Footnote 4
);

CREATE TABLE bookings (
    booking_id       INTEGER        PRIMARY KEY,
    customer_id      INTEGER        NOT NULL REFERENCES customers(customer_id),
    property_id      INTEGER        NOT NULL REFERENCES properties(property_id),
    booking_date     DATE           NOT NULL,
    checkin_date     DATE           NOT NULL,
    checkout_date    DATE           NOT NULL,
    room_type        VARCHAR(10)    NOT NULL CHECK (room_type IN ('Standard','Deluxe','Suite')),
    num_rooms        INTEGER        NOT NULL CHECK (num_rooms > 0),               -- Footnote 3
    nights           INTEGER        NOT NULL CHECK (nights > 0),
    booking_channel  VARCHAR(20)    NOT NULL
                     CHECK (booking_channel IN ('Direct Website','OTA','Travel Agent','Corporate Portal')),
    adr              DECIMAL(10,2)  NOT NULL CHECK (adr > 0),
    discount_amount  DECIMAL(12,2)  NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    coupon_code      VARCHAR(10),
    total_amount     DECIMAL(12,2)  NOT NULL CHECK (total_amount >= 0),
    payment_method   VARCHAR(15)    NOT NULL,
    booking_status   VARCHAR(10)    NOT NULL
                     CHECK (booking_status IN ('Completed','Cancelled','No-Show')),
    CHECK (checkout_date > checkin_date)                                          -- Footnote 1
);

CREATE TABLE reviews (
    booking_id      INTEGER       PRIMARY KEY REFERENCES bookings(booking_id),
    review_rating   DECIMAL(3,1)  NOT NULL CHECK (review_rating BETWEEN 1 AND 10), -- Footnote 6: raw scale kept
    review_date     DATE          NOT NULL
);

CREATE TABLE bookings_rejected (            -- quarantine for rows failing the CHECKs
    booking_id      INTEGER PRIMARY KEY,
    reject_reason   VARCHAR(40) NOT NULL
);

CREATE INDEX idx_bookings_property ON bookings(property_id, booking_status);
CREATE INDEX idx_bookings_customer ON bookings(customer_id, checkin_date);
CREATE INDEX idx_properties_city   ON properties(property_city);
