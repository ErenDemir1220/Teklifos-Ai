# EsnafOS AI Application Surfaces

Eren owns the integration layer and the two user-facing application surfaces:

- `mobile-ui/`: mobile application;
- `web-ui/`: responsive web application;
- `client/`: Expo Router ile Android, iOS ve web için çalışan ortak uygulama;
- `shared/`: screen flow, API contract, terminology, and reusable design rules.

Both applications will call the same campaign-recommendation API. Business
rules must remain in `../optimization`; they must not be duplicated
inside either user interface.

The first universal client milestone is implemented in `client/`: registration,
login, verification, workspace/product selection, recommendation, alternatives,
manual override, and campaign history all call the real backend API.

The product will use a centrally managed online backend. Product, campaign,
analysis, and account data will be stored by this backend so that a business
owner can continue the same workflow across web and mobile. The MVP will not
support offline writes.

The approved architecture decision and its boundaries are recorded in
[`architecture-decision.md`](architecture-decision.md).
