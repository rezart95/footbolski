# Changelog

All notable changes to Footbolski are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/): a minor version for each feature that reached the group, a patch for fixes and maintenance. Every version is a git tag (`v1.22.1`) with a matching GitHub release.

Versions before 1.22.1 were reconstructed from the commit history when version tracking started, and each tag points at the commit where that release went live.

## [1.22.2] - 2026-12-18

### Fixed
- Two people tapping join for the last spot at the same moment could both be confirmed, leaving a match over capacity. Joining and leaving now take turns.
- Joining or leaving after full time is refused. An old invite link used to add someone to a finished match, and the cost split then charged them for a game they did not play.
- A second tap or a retry on the team split could split the teams twice and pay for Claude twice. It now waits and is told the teams are already done.

### Added
- The first automated tests: money rounding, the team solver, organiser access, upload detection and the join and leave rules.

### Changed
- The match list counts players with one query instead of two per match.
- CLAUDE.md describes the current app (WhatsApp messaging, the poster design, the judge-solve-explain split) instead of the removed push notifications and the old theme.

### Removed
- The first-generation team split that asked Claude for the teams directly, its prompt and its dry-run script. Production no longer used any of it.
- An unused dependency, an empty generated file and a notes file.

## [1.22.1] - 2026-12-11

### Added
- Version tracking: this changelog, a git tag and GitHub release for every version, and the version in `frontend/package.json`, `backend/pyproject.toml` and the backend health check.

### Changed
- The README shows three screenshots of a real match in place of the walkthrough video.
- `vite-plugin-pwa` is a development dependency, so its build-only tooling is no longer counted as part of the app.
- The team-split dry run uses fictional players.

## [1.22.0] - 2026-12-10

### Security
- Phone numbers, scouting notes, card edits and card deletion need an admin key that admins enter once per device. Typing an admin's name is no longer enough.
- Each new match gets an organiser token kept on the phone that created it. Cancelling, deleting, pricing, splitting teams, moving players, rating guests and sending reminders need that token or the admin key.
- Scouting notes are no longer part of the public player list.
- Photo uploads accept only real JPEG, PNG and WebP files up to 10 MB, identified by their content.
- The backend container runs as an unprivileged user, and the API docs are off in production.
- Dependencies with known advisories were upgraded, including React Router 7 and Vite 7.
- Every push and pull request is scanned for secrets.

### Changed
- The seed data uses fictional players, and infrastructure details moved out of the public repository.

## [1.21.0] - 2026-11-01

### Added
- Matches can be priced after full time. The organiser enters the bill, the app splits it over the players (rounding up to the next grosz), and the WhatsApp payment request goes out twelve hours later, never during quiet hours.

## [1.20.2] - 2026-10-28

### Fixed
- Wording on the team split ([#35](https://github.com/rezart95/footbolski/issues/35)).

## [1.20.1] - 2026-10-20

### Fixed
- The match sheet, team display and pitch now render properly on every screen ([#33](https://github.com/rezart95/footbolski/issues/33)).

## [1.20.0] - 2026-10-05

### Added
- A poster-style landing page for visitors, with live numbers from a public stats endpoint.
- A You tab with each player's match history and payments.
- A written design system in `DESIGN.md` and product context in `PRODUCT.md`.

### Changed
- The whole app was redesigned in the printed-poster look: red and blue for the two teams, ochre for money, flat ink fields.

### Removed
- The separate Pitch tab. The pitch now lives in the match sheet.

## [1.19.0] - 2026-09-17

### Changed
- The team split was rebuilt. Claude now judges each player and an exhaustive solver builds the teams, then Claude explains the finished split. On a real 14-player match the strength gap dropped from 1.79 to 0.03.
- Backend dependencies install from the lockfile.

## [1.18.1] - 2026-09-12

### Fixed
- Existing members are no longer sent through the WhatsApp group gate when they open the app on a new device ([#28](https://github.com/rezart95/footbolski/issues/28)).

## [1.18.0] - 2026-08-27

### Changed
- A player's key attributes are visible on their card at first glance, and a passing rating replaces the old attribute tags ([#24](https://github.com/rezart95/footbolski/issues/24), [#26](https://github.com/rezart95/footbolski/issues/26)).

## [1.17.0] - 2026-08-24

### Added
- New members are invited to join the group's WhatsApp community from the app ([#22](https://github.com/rezart95/footbolski/issues/22)).
- A script to refresh the local database from production.

## [1.16.1] - 2026-08-14

### Changed
- The five-day invite for core players and the Man of the Match messages are switched off by configuration, so both can return without code changes.

## [1.16.0] - 2026-08-04

### Added
- Scouting notes on player cards, used by the team split.
- The Man of the Match winner is announced after voting closes.
- Admins can set phone numbers in the admin portal.

### Changed
- WhatsApp messages go through Twilio, using the reformatted, approved templates.

### Fixed
- Delivery receipts are tracked correctly.

## [1.15.0] - 2026-07-28

### Removed
- Web Push. WhatsApp is now the only notification channel.

## [1.14.0] - 2026-07-26

### Added
- An admin portal for managing player cards.
- An add-to-calendar button on the match.

### Changed
- Smoother WhatsApp delivery and reply handling.

## [1.13.0] - 2026-07-24

### Added
- Matches can be shared and added to a calendar (`.ics`).

### Changed
- Organisers send reminders from a pop-up, and player cards were reworked.

## [1.12.0] - 2026-07-23

### Changed
- WhatsApp messages go directly through Meta's Cloud API, with updated templates.

## [1.11.0] - 2026-07-22

### Added
- A WhatsApp invite ladder before each match, automatic payment reminders and a secret Man of the Match vote after full time.
- A developer guide.

## [1.10.0] - 2026-07-18

### Added
- Terms of use with recorded consent.

### Changed
- Phone numbers are kept confidential.

### Fixed
- Match times are handled in Warsaw time, so daylight saving no longer shifts kickoff.

## [1.9.1] - 2026-07-15

### Changed
- Layout refinements across matches, the pitch and player cards.

## [1.9.0] - 2026-07-03

### Added
- Payment methods on a match (BLIK, Revolut or bank transfer) with the handle to pay to.
- A phone number field for players.

## [1.8.0] - 2026-07-03

### Added
- The app can be installed: an install banner with the native prompt on Android and step-by-step instructions on iOS.
- Venue addresses open in Apple Maps or Google Maps.

### Changed
- Clearer match times.

## [1.7.0] - 2026-06-17

### Removed
- The push notification opt-in prompt, as part of a cleanup.

## [1.6.1] - 2026-06-09

### Changed
- Small improvements to the players page.

## [1.6.0] - 2026-06-07

### Added
- Payment details on the match: price per person and who to pay.
- A player card is required before joining a match.
- Organisers can delete a match.

### Changed
- Creating a match is quicker, with better defaults.

## [1.5.1] - 2026-06-06

### Fixed
- Notification delivery (key format and configuration).

## [1.5.0] - 2026-05-31

### Added
- Payment reminders by Web Push and SMS, with a Remind button for the organiser.
- Phone numbers on player cards.

## [1.4.0] - 2026-05-29

### Added
- Matches are marked completed automatically after kickoff.

### Fixed
- Frontend serving in production.

## [1.3.0] - 2026-05-28

### Added
- The team split shows its reasoning and suggested swaps.

### Changed
- A more balanced team split, refreshed live on the match page.

## [1.2.0] - 2026-05-26

### Added
- Richer player cards: physical profile and attribute ratings, browsed in a carousel.

## [1.1.0] - 2026-05-25

### Added
- Ratings for guests without a player card, used by the team split.
- Player cards can be deleted while past matches keep their names.

### Changed
- A stronger team-split agent.

## [1.0.0] - 2026-05-23

### Added
- First release for the group: matches with a capacity limit and a waitlist that promotes the next player automatically, payment tracking, player cards with photos, a team split by Claude with a fallback draft, and a drag-and-drop pitch.

[1.22.2]: https://github.com/rezart95/footbolski/compare/v1.22.1...v1.22.2
[1.22.1]: https://github.com/rezart95/footbolski/compare/v1.22.0...v1.22.1
[1.22.0]: https://github.com/rezart95/footbolski/compare/v1.21.0...v1.22.0
[1.21.0]: https://github.com/rezart95/footbolski/compare/v1.20.2...v1.21.0
[1.20.2]: https://github.com/rezart95/footbolski/compare/v1.20.1...v1.20.2
[1.20.1]: https://github.com/rezart95/footbolski/compare/v1.20.0...v1.20.1
[1.20.0]: https://github.com/rezart95/footbolski/compare/v1.19.0...v1.20.0
[1.19.0]: https://github.com/rezart95/footbolski/compare/v1.18.1...v1.19.0
[1.18.1]: https://github.com/rezart95/footbolski/compare/v1.18.0...v1.18.1
[1.18.0]: https://github.com/rezart95/footbolski/compare/v1.17.0...v1.18.0
[1.17.0]: https://github.com/rezart95/footbolski/compare/v1.16.1...v1.17.0
[1.16.1]: https://github.com/rezart95/footbolski/compare/v1.16.0...v1.16.1
[1.16.0]: https://github.com/rezart95/footbolski/compare/v1.15.0...v1.16.0
[1.15.0]: https://github.com/rezart95/footbolski/compare/v1.14.0...v1.15.0
[1.14.0]: https://github.com/rezart95/footbolski/compare/v1.13.0...v1.14.0
[1.13.0]: https://github.com/rezart95/footbolski/compare/v1.12.0...v1.13.0
[1.12.0]: https://github.com/rezart95/footbolski/compare/v1.11.0...v1.12.0
[1.11.0]: https://github.com/rezart95/footbolski/compare/v1.10.0...v1.11.0
[1.10.0]: https://github.com/rezart95/footbolski/compare/v1.9.1...v1.10.0
[1.9.1]: https://github.com/rezart95/footbolski/compare/v1.9.0...v1.9.1
[1.9.0]: https://github.com/rezart95/footbolski/compare/v1.8.0...v1.9.0
[1.8.0]: https://github.com/rezart95/footbolski/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/rezart95/footbolski/compare/v1.6.1...v1.7.0
[1.6.1]: https://github.com/rezart95/footbolski/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/rezart95/footbolski/compare/v1.5.1...v1.6.0
[1.5.1]: https://github.com/rezart95/footbolski/compare/v1.5.0...v1.5.1
[1.5.0]: https://github.com/rezart95/footbolski/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/rezart95/footbolski/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/rezart95/footbolski/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/rezart95/footbolski/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/rezart95/footbolski/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/rezart95/footbolski/releases/tag/v1.0.0
