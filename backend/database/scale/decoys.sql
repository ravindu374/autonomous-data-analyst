-- Step 13 scale test: decoy tables for the olist_scale database.
-- 26 tables and 148 columns from two public sample databases, merged
-- into one schema beside the 11 Olist tables, as the CHESS paper merged BIRD
-- databases (Section 4.1.1). None of the 80 questions needs them.
--   music_* : Chinook, an online music store (github.com/lerocha/chinook-database, MIT licence)
--   dvd_*   : Sakila, a DVD rental shop (MySQL sample database, BSD licence; SQLite copy
--             from github.com/bradleygrant/sakila-sqlite3). Left out: film_text (empty)
--             and staff.picture / staff.password.
-- Names are snake_case with a prefix; the descriptions are ours, written in the
-- same style as the Olist ones. load_scale.py runs this file, copies the rows in,
-- then runs decoy_keys.sql. Safe to rerun: it drops these tables first.

DROP TABLE IF EXISTS music_album, music_artist, music_customer, music_employee, music_genre, music_invoice, music_invoice_line, music_media_type, music_playlist, music_playlist_track, music_track, dvd_actor, dvd_address, dvd_category, dvd_city, dvd_country, dvd_customer, dvd_film, dvd_film_actor, dvd_film_category, dvd_inventory, dvd_language, dvd_payment, dvd_rental, dvd_staff, dvd_store CASCADE;

CREATE TABLE music_album (
    album_id               INTEGER NOT NULL,
    title                  VARCHAR(160) NOT NULL,
    artist_id              INTEGER NOT NULL,
    PRIMARY KEY (album_id)
);
COMMENT ON TABLE music_album IS 'stores the albums an online music store sells, one row per album';
COMMENT ON COLUMN music_album.album_id IS 'unique id of the album';
COMMENT ON COLUMN music_album.title IS 'album title';
COMMENT ON COLUMN music_album.artist_id IS 'the artist who made the album';

CREATE TABLE music_artist (
    artist_id              INTEGER NOT NULL,
    name                   VARCHAR(120),
    PRIMARY KEY (artist_id)
);
COMMENT ON TABLE music_artist IS 'stores the recording artists whose songs an online music store sells';
COMMENT ON COLUMN music_artist.artist_id IS 'unique id of the artist';
COMMENT ON COLUMN music_artist.name IS 'artist or band name';

CREATE TABLE music_customer (
    customer_id            INTEGER NOT NULL,
    first_name             VARCHAR(40) NOT NULL,
    last_name              VARCHAR(20) NOT NULL,
    company                VARCHAR(80),
    address                VARCHAR(70),
    city                   VARCHAR(40),
    state                  VARCHAR(40),
    country                VARCHAR(40),
    postal_code            VARCHAR(10),
    phone                  VARCHAR(24),
    fax                    VARCHAR(24),
    email                  VARCHAR(60) NOT NULL,
    support_rep_id         INTEGER,
    PRIMARY KEY (customer_id)
);
COMMENT ON TABLE music_customer IS 'stores the customers of an online music store, with contact details and their support representative';
COMMENT ON COLUMN music_customer.customer_id IS 'unique id of the customer';
COMMENT ON COLUMN music_customer.first_name IS 'customer''s first name';
COMMENT ON COLUMN music_customer.last_name IS 'customer''s last name';
COMMENT ON COLUMN music_customer.company IS 'customer''s company, if any';
COMMENT ON COLUMN music_customer.address IS 'street address';
COMMENT ON COLUMN music_customer.city IS 'city the customer lives in';
COMMENT ON COLUMN music_customer.state IS 'state or province code';
COMMENT ON COLUMN music_customer.country IS 'country the customer lives in';
COMMENT ON COLUMN music_customer.postal_code IS 'postal code';
COMMENT ON COLUMN music_customer.phone IS 'phone number';
COMMENT ON COLUMN music_customer.fax IS 'fax number';
COMMENT ON COLUMN music_customer.email IS 'email address';
COMMENT ON COLUMN music_customer.support_rep_id IS 'employee id of the customer''s support representative';

CREATE TABLE music_employee (
    employee_id            INTEGER NOT NULL,
    last_name              VARCHAR(20) NOT NULL,
    first_name             VARCHAR(20) NOT NULL,
    title                  VARCHAR(30),
    reports_to             INTEGER,
    birth_date             TIMESTAMP,
    hire_date              TIMESTAMP,
    address                VARCHAR(70),
    city                   VARCHAR(40),
    state                  VARCHAR(40),
    country                VARCHAR(40),
    postal_code            VARCHAR(10),
    phone                  VARCHAR(24),
    fax                    VARCHAR(24),
    email                  VARCHAR(60),
    PRIMARY KEY (employee_id)
);
COMMENT ON TABLE music_employee IS 'stores the employees of an online music store and who they report to';
COMMENT ON COLUMN music_employee.employee_id IS 'unique id of the employee';
COMMENT ON COLUMN music_employee.last_name IS 'employee''s last name';
COMMENT ON COLUMN music_employee.first_name IS 'employee''s first name';
COMMENT ON COLUMN music_employee.title IS 'job title';
COMMENT ON COLUMN music_employee.reports_to IS 'employee id of this employee''s manager';
COMMENT ON COLUMN music_employee.birth_date IS 'date of birth';
COMMENT ON COLUMN music_employee.hire_date IS 'date the employee was hired';
COMMENT ON COLUMN music_employee.address IS 'street address';
COMMENT ON COLUMN music_employee.city IS 'city';
COMMENT ON COLUMN music_employee.state IS 'state or province code';
COMMENT ON COLUMN music_employee.country IS 'country';
COMMENT ON COLUMN music_employee.postal_code IS 'postal code';
COMMENT ON COLUMN music_employee.phone IS 'phone number';
COMMENT ON COLUMN music_employee.fax IS 'fax number';
COMMENT ON COLUMN music_employee.email IS 'email address';

CREATE TABLE music_genre (
    genre_id               INTEGER NOT NULL,
    name                   VARCHAR(120),
    PRIMARY KEY (genre_id)
);
COMMENT ON TABLE music_genre IS 'stores the music genres (rock, jazz and so on) of an online music store';
COMMENT ON COLUMN music_genre.genre_id IS 'unique id of the genre';
COMMENT ON COLUMN music_genre.name IS 'genre name, e.g. Rock or Jazz';

CREATE TABLE music_invoice (
    invoice_id             INTEGER NOT NULL,
    customer_id            INTEGER NOT NULL,
    invoice_date           TIMESTAMP NOT NULL,
    billing_address        VARCHAR(70),
    billing_city           VARCHAR(40),
    billing_state          VARCHAR(40),
    billing_country        VARCHAR(40),
    billing_postal_code    VARCHAR(10),
    total                  NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (invoice_id)
);
COMMENT ON TABLE music_invoice IS 'stores the purchases of an online music store, one invoice per purchase, with billing address and total';
COMMENT ON COLUMN music_invoice.invoice_id IS 'unique id of the invoice';
COMMENT ON COLUMN music_invoice.customer_id IS 'customer who made the purchase';
COMMENT ON COLUMN music_invoice.invoice_date IS 'date and time of the purchase';
COMMENT ON COLUMN music_invoice.billing_address IS 'billing street address';
COMMENT ON COLUMN music_invoice.billing_city IS 'billing city';
COMMENT ON COLUMN music_invoice.billing_state IS 'billing state or province';
COMMENT ON COLUMN music_invoice.billing_country IS 'billing country';
COMMENT ON COLUMN music_invoice.billing_postal_code IS 'billing postal code';
COMMENT ON COLUMN music_invoice.total IS 'total amount of the invoice';

CREATE TABLE music_invoice_line (
    invoice_line_id        INTEGER NOT NULL,
    invoice_id             INTEGER NOT NULL,
    track_id               INTEGER NOT NULL,
    unit_price             NUMERIC(10,2) NOT NULL,
    quantity               INTEGER NOT NULL,
    PRIMARY KEY (invoice_line_id)
);
COMMENT ON TABLE music_invoice_line IS 'stores the songs bought on each online music store invoice, one row per song';
COMMENT ON COLUMN music_invoice_line.invoice_line_id IS 'unique id of the invoice line';
COMMENT ON COLUMN music_invoice_line.invoice_id IS 'the invoice';
COMMENT ON COLUMN music_invoice_line.track_id IS 'the song bought';
COMMENT ON COLUMN music_invoice_line.unit_price IS 'price paid for one copy of the song';
COMMENT ON COLUMN music_invoice_line.quantity IS 'number of copies bought';

CREATE TABLE music_media_type (
    media_type_id          INTEGER NOT NULL,
    name                   VARCHAR(120),
    PRIMARY KEY (media_type_id)
);
COMMENT ON TABLE music_media_type IS 'stores the file formats of an online music store''s songs';
COMMENT ON COLUMN music_media_type.media_type_id IS 'unique id of the file format';
COMMENT ON COLUMN music_media_type.name IS 'file format name, e.g. MPEG audio file';

CREATE TABLE music_playlist (
    playlist_id            INTEGER NOT NULL,
    name                   VARCHAR(120),
    PRIMARY KEY (playlist_id)
);
COMMENT ON TABLE music_playlist IS 'stores the playlists of an online music store';
COMMENT ON COLUMN music_playlist.playlist_id IS 'unique id of the playlist';
COMMENT ON COLUMN music_playlist.name IS 'playlist name';

CREATE TABLE music_playlist_track (
    playlist_id            INTEGER NOT NULL,
    track_id               INTEGER NOT NULL,
    PRIMARY KEY (playlist_id, track_id)
);
COMMENT ON TABLE music_playlist_track IS 'links an online music store''s playlists to their songs, one row per song per playlist';
COMMENT ON COLUMN music_playlist_track.playlist_id IS 'the playlist';
COMMENT ON COLUMN music_playlist_track.track_id IS 'a song on the playlist';

CREATE TABLE music_track (
    track_id               INTEGER NOT NULL,
    name                   VARCHAR(200) NOT NULL,
    album_id               INTEGER,
    media_type_id          INTEGER NOT NULL,
    genre_id               INTEGER,
    composer               VARCHAR(220),
    milliseconds           INTEGER NOT NULL,
    bytes                  INTEGER,
    unit_price             NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (track_id)
);
COMMENT ON TABLE music_track IS 'stores the songs an online music store sells, with length, file size and price';
COMMENT ON COLUMN music_track.track_id IS 'unique id of the song';
COMMENT ON COLUMN music_track.name IS 'song title';
COMMENT ON COLUMN music_track.album_id IS 'album the song is on';
COMMENT ON COLUMN music_track.media_type_id IS 'file format of the song';
COMMENT ON COLUMN music_track.genre_id IS 'genre of the song';
COMMENT ON COLUMN music_track.composer IS 'composer or composers of the song';
COMMENT ON COLUMN music_track.milliseconds IS 'length of the song in milliseconds';
COMMENT ON COLUMN music_track.bytes IS 'file size of the song in bytes';
COMMENT ON COLUMN music_track.unit_price IS 'price of one download of the song';

CREATE TABLE dvd_actor (
    actor_id               INTEGER NOT NULL,
    first_name             VARCHAR(45) NOT NULL,
    last_name              VARCHAR(45) NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (actor_id)
);
COMMENT ON TABLE dvd_actor IS 'stores the actors in a DVD rental shop''s films';
COMMENT ON COLUMN dvd_actor.actor_id IS 'unique id of the actor';
COMMENT ON COLUMN dvd_actor.first_name IS 'actor''s first name';
COMMENT ON COLUMN dvd_actor.last_name IS 'actor''s last name';
COMMENT ON COLUMN dvd_actor.last_update IS 'when this row was last changed';

CREATE TABLE dvd_address (
    address_id             INTEGER NOT NULL,
    address                VARCHAR(50) NOT NULL,
    address2               VARCHAR(50),
    district               VARCHAR(20) NOT NULL,
    city_id                INTEGER NOT NULL,
    postal_code            VARCHAR(10),
    phone                  VARCHAR(20) NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (address_id)
);
COMMENT ON TABLE dvd_address IS 'stores the street addresses of a DVD rental shop''s customers, staff and stores';
COMMENT ON COLUMN dvd_address.address_id IS 'unique id of the address';
COMMENT ON COLUMN dvd_address.address IS 'first line of the street address';
COMMENT ON COLUMN dvd_address.address2 IS 'second line of the street address';
COMMENT ON COLUMN dvd_address.district IS 'district or region';
COMMENT ON COLUMN dvd_address.city_id IS 'city of the address';
COMMENT ON COLUMN dvd_address.postal_code IS 'postal code';
COMMENT ON COLUMN dvd_address.phone IS 'phone number';
COMMENT ON COLUMN dvd_address.last_update IS 'when this row was last changed';

CREATE TABLE dvd_category (
    category_id            SMALLINT NOT NULL,
    name                   VARCHAR(25) NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (category_id)
);
COMMENT ON TABLE dvd_category IS 'stores the film categories (action, comedy and so on) of a DVD rental shop';
COMMENT ON COLUMN dvd_category.category_id IS 'unique id of the film category';
COMMENT ON COLUMN dvd_category.name IS 'category name, e.g. Action or Comedy';
COMMENT ON COLUMN dvd_category.last_update IS 'when this row was last changed';

CREATE TABLE dvd_city (
    city_id                INTEGER NOT NULL,
    city                   VARCHAR(50) NOT NULL,
    country_id             SMALLINT NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (city_id)
);
COMMENT ON TABLE dvd_city IS 'stores the cities used in a DVD rental shop''s addresses';
COMMENT ON COLUMN dvd_city.city_id IS 'unique id of the city';
COMMENT ON COLUMN dvd_city.city IS 'city name';
COMMENT ON COLUMN dvd_city.country_id IS 'country the city is in';
COMMENT ON COLUMN dvd_city.last_update IS 'when this row was last changed';

CREATE TABLE dvd_country (
    country_id             SMALLINT NOT NULL,
    country                VARCHAR(50) NOT NULL,
    last_update            TIMESTAMP,
    PRIMARY KEY (country_id)
);
COMMENT ON TABLE dvd_country IS 'stores the countries used in a DVD rental shop''s addresses';
COMMENT ON COLUMN dvd_country.country_id IS 'unique id of the country';
COMMENT ON COLUMN dvd_country.country IS 'country name';
COMMENT ON COLUMN dvd_country.last_update IS 'when this row was last changed';

CREATE TABLE dvd_customer (
    customer_id            INTEGER NOT NULL,
    store_id               INTEGER NOT NULL,
    first_name             VARCHAR(45) NOT NULL,
    last_name              VARCHAR(45) NOT NULL,
    email                  VARCHAR(50),
    address_id             INTEGER NOT NULL,
    active                 CHAR(1) NOT NULL,
    create_date            TIMESTAMP NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (customer_id)
);
COMMENT ON TABLE dvd_customer IS 'stores the customers of a DVD rental shop';
COMMENT ON COLUMN dvd_customer.customer_id IS 'unique id of the customer';
COMMENT ON COLUMN dvd_customer.store_id IS 'customer''s home shop';
COMMENT ON COLUMN dvd_customer.first_name IS 'customer''s first name';
COMMENT ON COLUMN dvd_customer.last_name IS 'customer''s last name';
COMMENT ON COLUMN dvd_customer.email IS 'email address';
COMMENT ON COLUMN dvd_customer.address_id IS 'customer''s address';
COMMENT ON COLUMN dvd_customer.active IS '1 if the customer account is active';
COMMENT ON COLUMN dvd_customer.create_date IS 'date the customer joined';
COMMENT ON COLUMN dvd_customer.last_update IS 'when this row was last changed';

CREATE TABLE dvd_film (
    film_id                INTEGER NOT NULL,
    title                  VARCHAR(255) NOT NULL,
    description            TEXT,
    release_year           VARCHAR(4),
    language_id            SMALLINT NOT NULL,
    original_language_id   SMALLINT,
    rental_duration        SMALLINT NOT NULL,
    rental_rate            NUMERIC(4,2) NOT NULL,
    length                 SMALLINT,
    replacement_cost       NUMERIC(5,2) NOT NULL,
    rating                 VARCHAR(10),
    special_features       VARCHAR(100),
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (film_id)
);
COMMENT ON TABLE dvd_film IS 'stores the films a DVD rental shop rents out, with rental price, length and rating';
COMMENT ON COLUMN dvd_film.film_id IS 'unique id of the film';
COMMENT ON COLUMN dvd_film.title IS 'film title';
COMMENT ON COLUMN dvd_film.description IS 'short plot summary';
COMMENT ON COLUMN dvd_film.release_year IS 'year the film came out';
COMMENT ON COLUMN dvd_film.language_id IS 'language of the film';
COMMENT ON COLUMN dvd_film.original_language_id IS 'original language, if the film is dubbed';
COMMENT ON COLUMN dvd_film.rental_duration IS 'number of days one rental lasts';
COMMENT ON COLUMN dvd_film.rental_rate IS 'price to rent the film once';
COMMENT ON COLUMN dvd_film.length IS 'film length in minutes';
COMMENT ON COLUMN dvd_film.replacement_cost IS 'amount charged if the DVD is not returned';
COMMENT ON COLUMN dvd_film.rating IS 'film rating, e.g. PG or R';
COMMENT ON COLUMN dvd_film.special_features IS 'extras on the DVD, separated by commas';
COMMENT ON COLUMN dvd_film.last_update IS 'when this row was last changed';

CREATE TABLE dvd_film_actor (
    actor_id               INTEGER NOT NULL,
    film_id                INTEGER NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (actor_id, film_id)
);
COMMENT ON TABLE dvd_film_actor IS 'links a DVD rental shop''s films to their actors, one row per actor per film';
COMMENT ON COLUMN dvd_film_actor.actor_id IS 'the actor';
COMMENT ON COLUMN dvd_film_actor.film_id IS 'a film the actor appears in';
COMMENT ON COLUMN dvd_film_actor.last_update IS 'when this row was last changed';

CREATE TABLE dvd_film_category (
    film_id                INTEGER NOT NULL,
    category_id            SMALLINT NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (film_id, category_id)
);
COMMENT ON TABLE dvd_film_category IS 'links a DVD rental shop''s films to their category';
COMMENT ON COLUMN dvd_film_category.film_id IS 'the film';
COMMENT ON COLUMN dvd_film_category.category_id IS 'the film''s category';
COMMENT ON COLUMN dvd_film_category.last_update IS 'when this row was last changed';

CREATE TABLE dvd_inventory (
    inventory_id           INTEGER NOT NULL,
    film_id                INTEGER NOT NULL,
    store_id               INTEGER NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (inventory_id)
);
COMMENT ON TABLE dvd_inventory IS 'stores the DVD copies each rental shop holds, one row per copy';
COMMENT ON COLUMN dvd_inventory.inventory_id IS 'unique id of the DVD copy';
COMMENT ON COLUMN dvd_inventory.film_id IS 'film on the DVD';
COMMENT ON COLUMN dvd_inventory.store_id IS 'shop that holds the copy';
COMMENT ON COLUMN dvd_inventory.last_update IS 'when this row was last changed';

CREATE TABLE dvd_language (
    language_id            SMALLINT NOT NULL,
    name                   VARCHAR(20) NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (language_id)
);
COMMENT ON TABLE dvd_language IS 'stores the languages of a DVD rental shop''s films';
COMMENT ON COLUMN dvd_language.language_id IS 'unique id of the language';
COMMENT ON COLUMN dvd_language.name IS 'language name';
COMMENT ON COLUMN dvd_language.last_update IS 'when this row was last changed';

CREATE TABLE dvd_payment (
    payment_id             INTEGER NOT NULL,
    customer_id            INTEGER NOT NULL,
    staff_id               SMALLINT NOT NULL,
    rental_id              INTEGER,
    amount                 NUMERIC(5,2) NOT NULL,
    payment_date           TIMESTAMP NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (payment_id)
);
COMMENT ON TABLE dvd_payment IS 'stores customer payments to a DVD rental shop, one row per payment';
COMMENT ON COLUMN dvd_payment.payment_id IS 'unique id of the payment';
COMMENT ON COLUMN dvd_payment.customer_id IS 'customer who paid';
COMMENT ON COLUMN dvd_payment.staff_id IS 'employee who took the payment';
COMMENT ON COLUMN dvd_payment.rental_id IS 'rental the payment is for';
COMMENT ON COLUMN dvd_payment.amount IS 'amount paid';
COMMENT ON COLUMN dvd_payment.payment_date IS 'date and time of the payment';
COMMENT ON COLUMN dvd_payment.last_update IS 'when this row was last changed';

CREATE TABLE dvd_rental (
    rental_id              INTEGER NOT NULL,
    rental_date            TIMESTAMP NOT NULL,
    inventory_id           INTEGER NOT NULL,
    customer_id            INTEGER NOT NULL,
    return_date            TIMESTAMP,
    staff_id               SMALLINT NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (rental_id)
);
COMMENT ON TABLE dvd_rental IS 'stores DVD rentals, one row per copy rented, with rental and return dates';
COMMENT ON COLUMN dvd_rental.rental_id IS 'unique id of the rental';
COMMENT ON COLUMN dvd_rental.rental_date IS 'date and time the DVD was rented';
COMMENT ON COLUMN dvd_rental.inventory_id IS 'the DVD copy rented';
COMMENT ON COLUMN dvd_rental.customer_id IS 'customer who rented it';
COMMENT ON COLUMN dvd_rental.return_date IS 'date and time the DVD came back; empty if not returned';
COMMENT ON COLUMN dvd_rental.staff_id IS 'employee who handled the rental';
COMMENT ON COLUMN dvd_rental.last_update IS 'when this row was last changed';

CREATE TABLE dvd_staff (
    staff_id               SMALLINT NOT NULL,
    first_name             VARCHAR(45) NOT NULL,
    last_name              VARCHAR(45) NOT NULL,
    address_id             INTEGER NOT NULL,
    email                  VARCHAR(50),
    store_id               INTEGER NOT NULL,
    active                 SMALLINT NOT NULL,
    username               VARCHAR(16) NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (staff_id)
);
COMMENT ON TABLE dvd_staff IS 'stores the employees of a DVD rental shop';
COMMENT ON COLUMN dvd_staff.staff_id IS 'unique id of the employee';
COMMENT ON COLUMN dvd_staff.first_name IS 'employee''s first name';
COMMENT ON COLUMN dvd_staff.last_name IS 'employee''s last name';
COMMENT ON COLUMN dvd_staff.address_id IS 'employee''s address';
COMMENT ON COLUMN dvd_staff.email IS 'email address';
COMMENT ON COLUMN dvd_staff.store_id IS 'shop where the employee works';
COMMENT ON COLUMN dvd_staff.active IS '1 if the employee still works there';
COMMENT ON COLUMN dvd_staff.username IS 'login name';
COMMENT ON COLUMN dvd_staff.last_update IS 'when this row was last changed';

CREATE TABLE dvd_store (
    store_id               INTEGER NOT NULL,
    manager_staff_id       SMALLINT NOT NULL,
    address_id             INTEGER NOT NULL,
    last_update            TIMESTAMP NOT NULL,
    PRIMARY KEY (store_id)
);
COMMENT ON TABLE dvd_store IS 'stores the shops of a DVD rental business, with their manager and address';
COMMENT ON COLUMN dvd_store.store_id IS 'unique id of the shop';
COMMENT ON COLUMN dvd_store.manager_staff_id IS 'staff id of the shop manager';
COMMENT ON COLUMN dvd_store.address_id IS 'address of the shop';
COMMENT ON COLUMN dvd_store.last_update IS 'when this row was last changed';
