-- Step 13: links between the decoy tables, added after their rows are in
-- (dvd_store and dvd_staff point at each other). load_scale.py runs this.

ALTER TABLE music_album ADD FOREIGN KEY (artist_id) REFERENCES music_artist (artist_id);
ALTER TABLE music_customer ADD FOREIGN KEY (support_rep_id) REFERENCES music_employee (employee_id);
ALTER TABLE music_employee ADD FOREIGN KEY (reports_to) REFERENCES music_employee (employee_id);
ALTER TABLE music_invoice ADD FOREIGN KEY (customer_id) REFERENCES music_customer (customer_id);
ALTER TABLE music_invoice_line ADD FOREIGN KEY (track_id) REFERENCES music_track (track_id);
ALTER TABLE music_invoice_line ADD FOREIGN KEY (invoice_id) REFERENCES music_invoice (invoice_id);
ALTER TABLE music_playlist_track ADD FOREIGN KEY (track_id) REFERENCES music_track (track_id);
ALTER TABLE music_playlist_track ADD FOREIGN KEY (playlist_id) REFERENCES music_playlist (playlist_id);
ALTER TABLE music_track ADD FOREIGN KEY (media_type_id) REFERENCES music_media_type (media_type_id);
ALTER TABLE music_track ADD FOREIGN KEY (genre_id) REFERENCES music_genre (genre_id);
ALTER TABLE music_track ADD FOREIGN KEY (album_id) REFERENCES music_album (album_id);
ALTER TABLE dvd_address ADD FOREIGN KEY (city_id) REFERENCES dvd_city (city_id);
ALTER TABLE dvd_city ADD FOREIGN KEY (country_id) REFERENCES dvd_country (country_id);
ALTER TABLE dvd_customer ADD FOREIGN KEY (address_id) REFERENCES dvd_address (address_id);
ALTER TABLE dvd_customer ADD FOREIGN KEY (store_id) REFERENCES dvd_store (store_id);
ALTER TABLE dvd_film ADD FOREIGN KEY (original_language_id) REFERENCES dvd_language (language_id);
ALTER TABLE dvd_film ADD FOREIGN KEY (language_id) REFERENCES dvd_language (language_id);
ALTER TABLE dvd_film_actor ADD FOREIGN KEY (film_id) REFERENCES dvd_film (film_id);
ALTER TABLE dvd_film_actor ADD FOREIGN KEY (actor_id) REFERENCES dvd_actor (actor_id);
ALTER TABLE dvd_film_category ADD FOREIGN KEY (category_id) REFERENCES dvd_category (category_id);
ALTER TABLE dvd_film_category ADD FOREIGN KEY (film_id) REFERENCES dvd_film (film_id);
ALTER TABLE dvd_inventory ADD FOREIGN KEY (film_id) REFERENCES dvd_film (film_id);
ALTER TABLE dvd_inventory ADD FOREIGN KEY (store_id) REFERENCES dvd_store (store_id);
ALTER TABLE dvd_payment ADD FOREIGN KEY (staff_id) REFERENCES dvd_staff (staff_id);
ALTER TABLE dvd_payment ADD FOREIGN KEY (customer_id) REFERENCES dvd_customer (customer_id);
ALTER TABLE dvd_payment ADD FOREIGN KEY (rental_id) REFERENCES dvd_rental (rental_id);
ALTER TABLE dvd_rental ADD FOREIGN KEY (customer_id) REFERENCES dvd_customer (customer_id);
ALTER TABLE dvd_rental ADD FOREIGN KEY (inventory_id) REFERENCES dvd_inventory (inventory_id);
ALTER TABLE dvd_rental ADD FOREIGN KEY (staff_id) REFERENCES dvd_staff (staff_id);
ALTER TABLE dvd_staff ADD FOREIGN KEY (address_id) REFERENCES dvd_address (address_id);
ALTER TABLE dvd_staff ADD FOREIGN KEY (store_id) REFERENCES dvd_store (store_id);
ALTER TABLE dvd_store ADD FOREIGN KEY (address_id) REFERENCES dvd_address (address_id);
ALTER TABLE dvd_store ADD FOREIGN KEY (manager_staff_id) REFERENCES dvd_staff (staff_id);
