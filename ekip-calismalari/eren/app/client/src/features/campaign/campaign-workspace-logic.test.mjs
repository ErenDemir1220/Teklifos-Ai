import assert from 'node:assert/strict';
import test from 'node:test';

import {
  campaignProgressStage,
  emptyProductForm,
  numberValue,
  productPayloadFromForm,
  selectedCampaignDecision,
  storedDecisionRank,
} from './campaign-workspace-logic.ts';

test('numberValue accepts Turkish decimal input and rejects blank input', () => {
  assert.equal(numberValue(' 12,50 '), 12.5);
  assert.equal(numberValue('20'), 20);
  assert.equal(Number.isNaN(numberValue('   ')), true);
});

test('productPayloadFromForm returns a normalized valid payload', () => {
  assert.deepEqual(productPayloadFromForm({
    ...emptyProductForm,
    name: '  Lego Seti  ',
    category: '  Oyuncak ',
    price: '150,50',
    cost: '100',
    stock: '12',
    customProfitTarget: true,
    profitTarget: 20,
  }), {
    name: 'Lego Seti',
    category: 'Oyuncak',
    price: 150.5,
    cost: 100,
    stock: 12,
    profit_target_percentage: 20,
    max_automatic_discount_percentage: null,
  });
});

test('productPayloadFromForm rejects invalid financial and stock values', () => {
  const valid = {
    ...emptyProductForm,
    name: 'Lego Seti',
    category: 'Oyuncak',
    price: '150',
    cost: '100',
    stock: '12',
  };
  assert.equal(productPayloadFromForm({ ...valid, price: '0' }), null);
  assert.equal(productPayloadFromForm({ ...valid, cost: '-1' }), null);
  assert.equal(productPayloadFromForm({ ...valid, stock: '1.5' }), null);
  assert.equal(productPayloadFromForm({ ...valid, stock: '' }), null);
});

test('storedDecisionRank preserves valid selections and applies safe fallbacks', () => {
  assert.equal(storedDecisionRank({ selected_decision_rank: 2 }, false), 2);
  assert.equal(storedDecisionRank({ selected_decision_rank: null }, false), 1);
  assert.equal(storedDecisionRank({ selected_decision_rank: null }, true), 0);
  assert.equal(storedDecisionRank({ selected_decision_rank: -1 }, false), 1);
});

test('selectedCampaignDecision resolves override, main and alternative decisions', () => {
  const override = { id: 'override' };
  const main = { id: 'main' };
  const alternative = { id: 'alternative' };
  const recommendation = {
    final_decision: override,
    system_recommendation: main,
    alternative_recommendations: [{ rank: 2, decision: alternative }],
  };
  assert.equal(selectedCampaignDecision(recommendation, 0), override);
  assert.equal(selectedCampaignDecision(recommendation, 1), main);
  assert.equal(selectedCampaignDecision(recommendation, 2), alternative);
  assert.equal(selectedCampaignDecision(recommendation, 3), null);
  assert.equal(selectedCampaignDecision(null, 1), null);
});

test('campaignProgressStage advances through the visible campaign workflow', () => {
  assert.equal(campaignProgressStage({
    hasProduct: false,
    hasGoal: false,
    hasRecommendation: false,
    hasPublication: false,
  }), 1);
  assert.equal(campaignProgressStage({
    hasProduct: true,
    hasGoal: false,
    hasRecommendation: false,
    hasPublication: false,
  }), 2);
  assert.equal(campaignProgressStage({
    hasProduct: true,
    hasGoal: true,
    hasRecommendation: false,
    hasPublication: false,
  }), 3);
  assert.equal(campaignProgressStage({
    hasProduct: true,
    hasGoal: true,
    hasRecommendation: true,
    hasPublication: false,
  }), 4);
  assert.equal(campaignProgressStage({
    hasProduct: true,
    hasGoal: true,
    hasRecommendation: true,
    hasPublication: true,
  }), 5);
});
