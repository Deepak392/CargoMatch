PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE provider (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    website TEXT NOT NULL,
    dataset_role TEXT NOT NULL CHECK (dataset_role IN ('candidate', 'comparison baseline')),
    review_status TEXT NOT NULL DEFAULT 'pending review' CHECK (review_status IN ('pending review', 'reviewed'))
) STRICT;

CREATE TABLE source (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    publisher TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE CHECK (url LIKE 'https://%'),
    source_type TEXT NOT NULL CHECK (source_type IN ('provider website', 'provider terms', 'event organiser')),
    accessed_on TEXT NOT NULL CHECK (date(accessed_on) = accessed_on)
) STRICT;

CREATE TABLE service (
    id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL REFERENCES provider(id),
    source_id TEXT NOT NULL REFERENCES source(id),
    cargo_family TEXT NOT NULL CHECK (cargo_family IN (
        'Artwork and display pieces', 'Musical instruments', 'IT equipment',
        'Industrial and precision equipment', 'Exhibition freight', 'General moving'
    )),
    service_role TEXT NOT NULL CHECK (service_role IN (
        'packing and transport', 'packing service', 'freight coordination', 'transport'
    )),
    advertised_service TEXT NOT NULL,
    chennai_scope TEXT NOT NULL,
    scope_kind TEXT NOT NULL CHECK (scope_kind IN (
        'local offering stated', 'Chennai pickup stated', 'Chennai operation stated',
        'event-specific', 'India-wide only', 'general terms'
    )),
    local_route_status TEXT NOT NULL CHECK (local_route_status IN (
        'local offering advertised', 'confirm specific route', 'not applicable'
    )),
    confirm_before_matching TEXT NOT NULL
) STRICT;

CREATE TABLE service_fact (
    id INTEGER PRIMARY KEY,
    service_id TEXT NOT NULL REFERENCES service(id),
    fact_type TEXT NOT NULL CHECK (fact_type IN ('cargo', 'packing', 'handling', 'coverage', 'limitation')),
    capability_key TEXT NOT NULL,
    fact_value TEXT NOT NULL,
    evidence_location TEXT NOT NULL,
    evidence_status TEXT NOT NULL CHECK (evidence_status IN ('provider advertised', 'published terms', 'organiser stated')),
    UNIQUE (service_id, capability_key)
) STRICT;

-- Record only written confirmations of the exact service above.
-- Keep private correspondence in its original system and store a reference here.
CREATE TABLE service_confirmation (
    service_id TEXT PRIMARY KEY REFERENCES service(id),
    evidence_reference TEXT NOT NULL CHECK (length(trim(evidence_reference)) > 0),
    confirmed_on TEXT NOT NULL CHECK (date(confirmed_on) IS confirmed_on),
    valid_until TEXT NOT NULL CHECK (date(valid_until) IS valid_until AND valid_until >= confirmed_on),
    confirmed_cargo_and_packing TEXT NOT NULL CHECK (length(trim(confirmed_cargo_and_packing)) > 0),
    confirmed_service_area TEXT NOT NULL CHECK (length(trim(confirmed_service_area)) > 0),
    confirmed_operating_limits TEXT NOT NULL CHECK (length(trim(confirmed_operating_limits)) > 0),
    confirmed_quote_and_availability_process TEXT NOT NULL CHECK (length(trim(confirmed_quote_and_availability_process)) > 0),
    approved_public_description TEXT NOT NULL CHECK (length(trim(approved_public_description)) > 0)
) STRICT;

INSERT INTO provider (id, name, website, dataset_role) VALUES
('CM-RP-001', 'MoveNXT', 'https://www.movenxt.in/', 'candidate'),
('CM-RP-002', 'Royal Express Courier', 'https://royalexpresscourier.in/', 'candidate'),
('CM-RP-003', 'Galaxy Couriers', 'https://galaxycouriers.com/', 'candidate'),
('CM-RP-004', 'Ankit Packers and Movers', 'https://ankit-packersandmovers.ueniweb.com/about-us/best-mover-in-chennai-6326353', 'candidate'),
('CM-RP-005', 'Grewal Transport Service', 'https://grewaltransportservice.com/', 'candidate'),
('CM-RP-006', 'Crown Workspace India', 'https://crownworkspace.com/in/', 'candidate'),
('CM-RP-007', 'MAS Packers', 'https://maspackers.com/', 'candidate'),
('CM-RP-008', 'BENZ Packaging', 'https://www.benz-packaging.com/', 'candidate'),
('CM-RP-009', 'Bonolo Shipping', 'https://www.bonoloshipping.com/', 'candidate'),
('CM-RP-010', 'SITE Event Logistics', 'https://www.siteeventlogistics.com/', 'candidate'),
('CM-RP-011', 'Porter', 'https://porter.in/', 'comparison baseline');

INSERT INTO source VALUES
('SRC-01', 'Fine art relocation in Chennai', 'MoveNXT', 'https://www.movenxt.in/domestic-fine-art-mobility/chennai/', 'provider website', '2026-12-12'),
('SRC-02', 'Art Work Courier Service in Chennai', 'Royal Express Courier', 'https://royalexpresscourier.in/specialised-courier-service/art-work-courier-service.php', 'provider website', '2026-12-12'),
('SRC-03', 'Musical Instrument Courier in Chennai', 'Galaxy Couriers', 'https://galaxycouriers.com/musical-instrument-courier-chennai/', 'provider website', '2026-12-12'),
('SRC-04', 'Fine Art Courier Service', 'Galaxy Couriers', 'https://galaxycouriers.com/fine-art-courier-service/', 'provider website', '2026-12-12'),
('SRC-05', 'Best Mover in Chennai', 'Ankit Packers and Movers', 'https://ankit-packersandmovers.ueniweb.com/about-us/best-mover-in-chennai-6326353', 'provider website', '2026-12-12'),
('SRC-06', 'Transport Services in Chennai', 'Grewal Transport Service', 'https://grewaltransportservice.com/transport-services-in-chennai', 'provider website', '2026-12-12'),
('SRC-07', 'IT Relocation Services', 'Crown Workspace India', 'https://crownworkspace.com/in/services/it-services/', 'provider website', '2026-12-12'),
('SRC-08', 'Industrial Wooden Packaging and Export Solutions', 'MAS Packers', 'https://maspackers.com/', 'provider website', '2026-12-12'),
('SRC-09', 'Industrial Equipment Packaging in Chennai', 'BENZ Packaging', 'https://www.benz-packaging.com/industrial-equipment-packaging-chennai.html', 'provider website', '2026-12-12'),
('SRC-10', 'Packaging and Delivery Services Chennai', 'Bonolo Shipping', 'https://www.bonoloshipping.com/packaging-delivery', 'provider website', '2026-12-12'),
('SRC-11', 'India Desal Shipping and Logistics', 'GM Events', 'https://exhibitor.indiadesal.com/shipping-logistics/', 'event organiser', '2026-12-12'),
('SRC-12', 'Packers and Movers in Chennai', 'Porter', 'https://porter.in/packers-and-movers/chennai', 'provider website', '2026-12-12'),
('SRC-13', 'Terms of Service', 'Porter', 'https://porter.in/terms-of-service', 'provider terms', '2026-12-12');

INSERT INTO service VALUES
('SVC-01','CM-RP-001','SRC-01','Artwork and display pieces','packing and transport','Fine art moving, packing, and crating','Pickup and delivery are advertised for Nungambakkam, Alwarpet, Adyar, and OMR. The page also lists intercity routes.','local offering stated','local offering advertised','Confirm both addresses, crate design, upright-only handling if needed, and vehicle assigned to the job.'),
('SVC-02','CM-RP-002','SRC-02','Artwork and display pieces','packing and transport','Specialised artwork courier service','The service page markets artwork packing and courier service in Chennai, with domestic and international scope.','Chennai operation stated','confirm specific route','Confirm an intra-Chennai route, the carrier handling each leg, and whether crating is included.'),
('SVC-03','CM-RP-003','SRC-03','Musical instruments','packing and transport','Instrument packing and courier service','Chennai doorstep pickup and onward domestic and international shipping are advertised.','Chennai pickup stated','confirm specific route','Confirm local delivery, whether the instrument needs a new case or crate, and the carrier for the route.'),
('SVC-04','CM-RP-003','SRC-04','Artwork and display pieces','packing and transport','Fine-art packing and fragile courier service','Chennai collection and onward domestic or international dispatch are described.','Chennai pickup stated','confirm specific route','Confirm local delivery and whether custom crating applies to the domestic shipment.'),
('SVC-05','CM-RP-004','SRC-05','Musical instruments','transport','Specialised piano removals','A Chennai mover advertises piano removals on its company page.','Chennai operation stated','confirm specific route','Confirm piano type, stair and lift access, dismantling, packing, handling equipment, and crew.'),
('SVC-06','CM-RP-005','SRC-06','IT equipment','packing and transport','Office and IT equipment relocation','The page describes commercial moves across Chennai and names OMR, Guindy, and Nungambakkam among example service areas.','local offering stated','local offering advertised','Confirm exact pickup and delivery, item-level packing specifications, and allocated vehicle.'),
('SVC-07','CM-RP-006','SRC-07','IT equipment','packing and transport','Server and data-centre relocation','The India-wide workspace service page describes the capability. This source does not establish a Chennai service lane.','India-wide only','confirm specific route','Confirm that the Workspace IT crew serves both Chennai addresses and covers the requested move size.'),
('SVC-08','CM-RP-007','SRC-08','Industrial and precision equipment','packing service','On-site industrial packaging and wooden crating','The company identifies Chennai as its base and advertises packing at customer facilities.','Chennai operation stated','not applicable','Confirm crate specification, dimensional limits, and whether transport needs a separate provider.'),
('SVC-09','CM-RP-008','SRC-09','Industrial and precision equipment','packing service','On-site industrial equipment packaging','The Chennai service page describes packing performed on the customer factory floor.','Chennai operation stated','not applicable','Confirm whether the provider accepts small prototype jobs, plus the required protection and packing dimensions.'),
('SVC-10','CM-RP-009','SRC-10','Industrial and precision equipment','packing and transport','Custom packaging and shipment services','The Chennai page lists custom crates for heavy or oversized equipment and describes local and international parcel services.','Chennai operation stated','confirm specific route','Confirm whether local delivery accepts the crated item and whether cushioning, collection, and transport are included together.'),
('SVC-11','CM-RP-010','SRC-11','Exhibition freight','freight coordination','India Desal 2026 exhibitor freight','The organiser lists SITE as its freight partner for the October 2026 event at ITC Grand Chola, Chennai.','event-specific','confirm specific route','Historical example. Confirm the current event appointment, access window, and any return or empty-crate services separately.'),
('SVC-12','CM-RP-011','SRC-12','General moving','packing and transport','Chennai packers and movers','The Chennai service page advertises packing and unpacking as part of relocation services.','local offering stated','local offering advertised','Confirm the specific cargo, packing method, and whether this is booked as a relocation or standalone goods transport.'),
('SVC-13','CM-RP-011','SRC-13','General moving','transport','Road goods transportation terms','General road freight terms. No Chennai-specific packing service is inferred from this document.','general terms','confirm specific route','Confirm the distinct service terms for the booked product and which party provides packing.');

INSERT INTO service_fact (service_id,fact_type,capability_key,fact_value,evidence_location,evidence_status) VALUES
('SVC-01','cargo','ART_PAINTINGS_SCULPTURES','Paintings and sculptures are listed as supported cargo.','What we move','provider advertised'),
('SVC-01','packing','CUSTOM_CRATING','Custom timber crates designed after an item survey.','Crating and packing in Chennai','provider advertised'),
('SVC-01','packing','ACID_FREE_WRAP','Acid-free wrapping is listed.','Crating and packing in Chennai','provider advertised'),
('SVC-01','packing','FOAM_LINING','Foam lining and corner guards are listed.','Crating and packing in Chennai','provider advertised'),
('SVC-01','handling','CONDITION_REPORT','Photographed condition report before sealing the crate and condition check at delivery.','Crating and packing in Chennai; How we work','provider advertised'),
('SVC-01','handling','AIR_RIDE_INTERCITY','Air-ride vehicles are advertised in the Chennai intercity corridor section.','Fine art routes from Chennai','provider advertised'),
('SVC-02','cargo','ART_PAINTINGS_SCULPTURES','Paintings, sculptures, and canvas prints are listed.','Art Work Courier Service in Chennai','provider advertised'),
('SVC-02','packing','CUSTOM_CRATING','Made-to-measure wooden crates are advertised for fragile or high-value art.','Custom Crating','provider advertised'),
('SVC-02','handling','SPECIALIST_HANDLING','White-glove handling is listed.','Your Trusted Partner for Safe Artwork Shipping','provider advertised'),
('SVC-02','handling','CLIMATE_CONTROLLED','Climate-controlled transport is advertised, with suitability dependent on shipment.','Your Trusted Partner for Safe Artwork Shipping','provider advertised'),
('SVC-03','cargo','PORTABLE_INSTRUMENTS','Examples include guitar, veena, mridangam, violin, and cello.','Instruments We Pack & Ship from Chennai','provider advertised'),
('SVC-03','packing','CUSTOM_CRATING','Custom wood crates can be provided where needed.','Our Professional Packing Process','provider advertised'),
('SVC-03','packing','REINFORCED_CARTON','Reinforced cartons and cushioning are advertised.','Domestic Musical Instrument Courier Services from Chennai','provider advertised'),
('SVC-03','handling','PICKUP_PHOTOS','Provider describes photographing the instrument before packing.','Our Professional Packing Process','provider advertised'),
('SVC-04','cargo','ART_PAINTINGS_SCULPTURES','Paintings, framed photographs, and sculptures are discussed as cargo.','Domestic vs International Fine Art Shipping','provider advertised'),
('SVC-04','packing','PACKING_AT_COLLECTION','Packing at collection is described.','Domestic vs International Fine Art Shipping','provider advertised'),
('SVC-04','packing','CUSTOM_CRATING_EXPORT','The page describes access to custom crates through the international packing team.','Domestic vs International Fine Art Shipping','provider advertised'),
('SVC-05','cargo','PIANO','The page offers specialised piano removals.','Best Mover in Chennai','provider advertised'),
('SVC-06','cargo','IT_EQUIPMENT','Lists workstations, servers, and networking equipment for commercial moves.','Office and commercial relocation section','provider advertised'),
('SVC-06','packing','ANTISTATIC_PACKING','Anti-static packing materials are advertised.','Office and commercial relocation section','provider advertised'),
('SVC-06','packing','SHOCK_PROTECTION','Shock-resistant packaging is advertised.','Office and commercial relocation section','provider advertised'),
('SVC-06','handling','CABLE_LABELING','Cable labelling and documentation for reinstallation are described.','Office and commercial relocation section','provider advertised'),
('SVC-07','cargo','IT_EQUIPMENT','Lists servers, switches, and networking equipment for relocation.','Server and Data Center Relocation','provider advertised'),
('SVC-07','packing','ANTISTATIC_PACKING','Anti-static packaging is included in the described server relocation process.','Server and Data Center Relocation','provider advertised'),
('SVC-07','handling','DISMANTLE_REINSTALL','Dismantling and reinstallation are listed for server relocation.','Server and Data Center Relocation','provider advertised'),
('SVC-08','cargo','INDUSTRIAL_INSTRUMENTS','The company describes instrument crates and machinery packing.','Three Decades of Precision Packing','provider advertised'),
('SVC-08','packing','CUSTOM_CRATING','Custom-dimension wooden crates and pallets are advertised.','Wooden Pallets & Crates','provider advertised'),
('SVC-08','packing','ON_SITE_PACKING','Packing can be performed on-site at customer facilities.','On-site Packing Services','provider advertised'),
('SVC-08','packing','DOMESTIC_PACKING','Domestic packing is advertised for road, rail, and warehouse use.','Domestic Packing','provider advertised'),
('SVC-09','cargo','INDUSTRIAL_EQUIPMENT','Examples include CNC machines, transformers, presses, and other equipment.','Industrial Equipment Packaging & Export Crating in Chennai','provider advertised'),
('SVC-09','packing','CUSTOM_CRATING','Wooden crates built around the equipment on the factory floor are advertised.','Wooden crating section','provider advertised'),
('SVC-09','packing','FOAM_CUSHIONING','EPE foam shock absorbers are described as part of the crating system.','Wooden crating section','provider advertised'),
('SVC-09','packing','MOISTURE_PROTECTION','Seaworthy vacuum packaging and anti-corrosion protection are advertised for industrial shipments.','Industrial Equipment Packaging & Export Crating in Chennai','provider advertised'),
('SVC-10','packing','CUSTOM_CRATING','Wooden crates and custom containers are listed for heavy or oversized equipment.','Packaging services','provider advertised'),
('SVC-10','packing','FOAM_CUSHIONING','Custom packaging lists foam and other protective materials.','Packaging services','provider advertised'),
('SVC-11','handling','EXHIBITOR_WAREHOUSE','The organiser lists advance receiving for courier and smaller exhibitor shipments.','Advanced Receiving Warehouse','organiser stated'),
('SVC-11','handling','DELIVERY_TO_STAND','The package includes direct delivery to the stand or a final leg from the receiving warehouse.','All-Inclusive Freight Package; Advanced Receiving Warehouse','organiser stated'),
('SVC-11','limitation','EVENT_SCOPE','Applies to the India Desal event listed for 27–28 October 2026.','Event heading and official logistics partner section','organiser stated'),
('SVC-12','packing','PACK_AND_UNPACK','Packing and unpacking are advertised as relocation services.','Packing and Unpacking','provider advertised'),
('SVC-13','limitation','FRAGILE_PACKING_RESPONSIBILITY','The road service terms direct the sender to pack fragile items carefully and exclude liability for damage caused by the sender''s poor packing.','Transportation of Goods by Road, clauses 2–3','published terms');

CREATE VIEW provider_review AS
SELECT p.id AS provider_id, p.name AS provider, p.website, p.dataset_role, p.review_status,
       s.id AS service_id, s.cargo_family, s.service_role, s.advertised_service,
       s.chennai_scope, s.scope_kind, s.local_route_status, s.confirm_before_matching,
       src.title AS source_title, src.url AS source_url, src.accessed_on,
       (SELECT count(*) FROM service_fact AS f WHERE f.service_id = s.id) AS fact_count
FROM provider AS p JOIN service AS s ON s.provider_id = p.id
JOIN source AS src ON src.id = s.source_id;

CREATE VIEW evidence_review AS
SELECT p.name AS provider, p.dataset_role, s.id AS service_id, s.cargo_family, s.service_role,
       f.fact_type, f.capability_key, f.fact_value, f.evidence_status, f.evidence_location,
       src.title AS source_title, src.url AS source_url, src.accessed_on
FROM service_fact AS f JOIN service AS s ON s.id = f.service_id
JOIN provider AS p ON p.id = s.provider_id JOIN source AS src ON src.id = s.source_id;

CREATE VIEW confirmation_review AS
SELECT pr.service_id, pr.provider, pr.cargo_family, pr.service_role, pr.source_url,
       pr.confirm_before_matching, c.confirmed_on, c.valid_until,
       CASE
           WHEN pr.dataset_role = 'comparison baseline' THEN 'comparison only'
           WHEN pr.scope_kind = 'event-specific' THEN 'event-specific reference'
           WHEN c.service_id IS NULL THEN 'awaiting written confirmation'
           WHEN c.confirmed_on > date('now') THEN 'confirmation not yet effective'
           WHEN c.valid_until < date('now') THEN 'confirmation expired'
           ELSE 'approved for listing'
       END AS publication_status
FROM provider_review AS pr
LEFT JOIN service_confirmation AS c ON c.service_id = pr.service_id;

-- The outgoing view uses the provider-approved description instead of research claims.
CREATE VIEW approved_service_listings AS
SELECT r.service_id, r.provider, r.cargo_family, r.service_role, c.approved_public_description,
       c.confirmed_cargo_and_packing, c.confirmed_service_area, c.confirmed_operating_limits,
       c.confirmed_quote_and_availability_process, c.confirmed_on, c.valid_until
FROM confirmation_review AS r JOIN service_confirmation AS c ON c.service_id = r.service_id
WHERE r.publication_status = 'approved for listing';

COMMIT;
