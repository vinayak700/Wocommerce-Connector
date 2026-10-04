# Merchant Workflow and Pilot Plan

## Workflow Hypothesis

A support operator answering an order-status question may need to search customer records, inspect the matching order, and review its notes. A read-only connector could reduce screen switching and make source facts easier to retrieve. This is a hypothesis, not a measured outcome.

## Discovery Before Building Further

- Which order questions occur most often, and which systems does an operator consult today?
- How are duplicate names or customers with multiple orders resolved?
- Which fields are necessary for the task, and which must be hidden from an agent?
- How fresh must order and inventory data be? What should happen when data is stale or incomplete?
- Which actions must remain human-approved, even if a future workflow supports writes?
- What would count as a correct answer, and who will review ambiguous cases?

## Pilot Measures

With merchant approval, compare the existing process and connector on the same representative cases. Record time to a correct answer, completion rate, unresolved and ambiguous cases, unsupported claims, stale-data incidents, operator corrections, and upstream request volume. Agree on acceptable thresholds before testing; do not claim impact until the pilot is measured.

## Current Boundary

This implementation is read-only and single-store. It has no caller identity, tenant isolation, write actions, webhook freshness, shipment events, or measured merchant impact. A production pilot needs merchant-approved access controls, a field-level data policy, audit and retention rules, a freshness target, and an operational owner.
