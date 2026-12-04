# Changelog

Notable project changes are recorded here in reverse chronological order.

## 2026-12-04

### Added
- Public read-only province and city APIs under `/api/v1/locations/`.
- Customer address CRUD endpoints, set-default endpoint, ownership enforcement, and address validation.
- PostgreSQL transaction/row-locking safeguards and concurrency coverage for default-address operations.
- Documentation for the completed Task 10 implementation and the next frontend phase.

### Changed
- Completed Task 10 geographic and customer-address work is now reflected in `README.md` and `PLAN.md`.
- Address representation uses `district` and `street`; Province is derived through City.
- The project plan now identifies the React + TypeScript + Vite foundation as the next phase.

### Verification
- Latest recorded full backend suite: 323 tests passed using the isolated test runner and separate test database.
- Task 10D was merged into `main` in commit `d52dae0`.

### Database note
- The guarded migration `addresses.0002_replace_address_line_with_district_and_street` has not been applied to the existing primary database. Review and explicit approval are required before applying it.
- The existing `medisa_db` database and real `backend/.env` must be preserved.
