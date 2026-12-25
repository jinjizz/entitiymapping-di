-- 100,000 buildings and 200,000 documents, to measure on. For an EMPTY database made by the schema job, never yours:
--   psql "$URL" -v ON_ERROR_STOP=1 -f scripts/load/fill.sql
-- Two in five documents are public. Nothing here is a claim about matching; it is only volume.
BEGIN;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM "PROPERTIES") THEN RAISE EXCEPTION 'this database is not empty'; END IF;
END $$;
INSERT INTO "SOURCES" (id, name, kind, root) VALUES (1, 'Load test', 'LOCAL_FOLDER', '/none');
INSERT INTO "PROPERTIES" (id, pin, property_code, street_number, street_name, city, state, zipcode, building_sqft,
                          lot_sqft, year_built, condition, grade, lat, long, is_listed)
SELECT n, lpad(n::text, 10, '0'), 'L-' || lpad(n::text, 7, '0'), (100 + n % 9900)::text,
       (ARRAY['Oak','Maple','Cedar','Pine','Lake','Hill','Park','River','Sunset','Union'])[1 + n % 10] || ' ' || (1 + n / 10 % 200)
         || (ARRAY[' Street',' Avenue',' Road',' Place'])[1 + n % 4],
       'City ' || n % 60, 'WA', (98000 + n % 300)::text, 1000 + n % 40000, 4000, 1950 + n % 70, 3, 7, 47.5, -122.2, n % 50 <> 0
FROM generate_series(1, 100000) n;
INSERT INTO "DOCUMENTS" (id, source_id, rel_path, folder, file_name, sha256, size_bytes, page_count, doc_type,
                         text_excerpt, status, top_score, created_at, updated_at)
SELECT n, 1, 'load/' || n || '.pdf', 'load', n || '.pdf', md5(n::text) || md5((-n)::text), 40000, 2,
       (ARRAY['BROCHURE','FLYER','FLOOR_PLAN','LEASE','RENT_ROLL'])[1 + n % 5], repeat('Load test document. ', 40),
       CASE WHEN n % 10 < 2 THEN 'NEEDS_REVIEW' ELSE 'AUTO_ACCEPTED' END, 0.97, now(), now()
FROM generate_series(1, 200000) n;
INSERT INTO "ASSIGNMENTS" (document_id, property_id, method, score, is_human_verified, is_published, updated_at)
SELECT id, 1 + id % 100000, 'AUTO', 0.97, false, doc_type IN ('BROCHURE','FLYER','FLOOR_PLAN'), now()
FROM "DOCUMENTS" WHERE status = 'AUTO_ACCEPTED';
SELECT setval('"PROPERTIES_id_seq"', 100000), setval('"DOCUMENTS_id_seq"', 200000);
COMMIT;
ANALYZE;
