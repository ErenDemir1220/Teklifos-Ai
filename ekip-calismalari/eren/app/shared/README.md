# Shared Mobile and Web Flow

Both application surfaces use the same MVP flow:

1. Product entry
2. Photo and stock analysis
3. Campaign recommendation
4. QR coupon and performance

The `/api/v1/campaigns/recommend` endpoint accepts the contract in
`../../integration/api-contracts/campaign-input.schema.json` and returns one main
recommendation plus up to two ranked alternatives. Mobile and web may render
the result differently but must show the same values and decision explanation.

The universal Expo client in `../client` implements this shared flow. Campaign
history comes from `GET /api/v1/campaigns`; deliberate later decisions use
`POST /api/v1/campaigns/{id}/override` without consuming a second quota.

The approved result-screen behavior is documented in
[`campaign-recommendation-flow.md`](campaign-recommendation-flow.md).
