# Codex Task: Improve the Existing HCM AI Credit System

## Objective

Improve the credit-management implementation that already exists in this
HCM AI Assistant. Do **not** replace it with a new system or perform a
broad refactor. First inspect the repository, understand the current
implementation, and make the smallest safe changes needed to support
predictable, rule-based credit pricing.

The product uses **fixed credit allocation and fixed credit
consumption**:

-   The product owner allocates a credit balance to each company.
-   An authorized company administrator/HR manager distributes company
    credits to employees.
-   Employees consume credits when they use eligible AI assistant
    capabilities.
-   Credit prices are predefined by the product, rather than calculated
    directly from LLM token usage.
-   Actual LLM/provider costs should be tracked separately for internal
    cost monitoring.

## Important constraints

1.  Preserve existing working credit functionality, APIs, data models,
    UI conventions, and project structure wherever possible.
2.  Do not introduce a new database, framework, queue, or external
    service unless the existing project clearly requires it.
3.  Do not hard-code pricing decisions throughout application code.
4.  Do not trust a client-supplied company ID, employee ID, role, credit
    price, complexity, or authorization result. Use authenticated
    server-side context.
5.  Never allow negative balances, cross-company access, or employee
    spending beyond their assigned balance.
6.  Do not deduct credits for rejected/out-of-scope requests.
7.  Do not silently charge a different amount after execution. Define
    and document the charging point and failure/refund behavior.
8.  Keep provider token/cost tracking separate from customer credit
    deductions.
9.  Avoid unrelated UI redesigns and overengineering.

## Phase 1 --- Inspect before changing

Inspect the existing repository and report:

-   Where credit allocation, distribution, balance checks, deductions,
    and transaction history are implemented.
-   Existing database/mock-data models and API routes.
-   How authenticated user, employee, company, and role information is
    obtained.
-   Where AI requests enter the application and where LLM/tool calls are
    made.
-   Existing tests and conventions.

Identify gaps and propose a short implementation plan before making
changes. Do not assume a particular framework or file layout.

## Phase 2 --- Fixed pricing configuration

Create or improve one centralized pricing configuration. Follow the
project's existing configuration pattern. If no suitable pattern exists,
use a simple configuration file or module.

Illustrative starting values only (confirm against existing product
decisions; do not overwrite established prices without approval):

  Complexity     Example customer charge
  ------------ -------------------------
  Simple                        1 credit
  Standard                    10 credits
  Complex                     50 credits

Keep the mapping between request category/intent and complexity separate
from the numeric prices. This allows product owners to adjust prices
without changing routing logic.

The pricing engine should accept a validated intent/operation and return
a known price. Unknown or unclassified operations must not default to
the highest price or be charged automatically; route them to a safe
clarification/fallback path.

## Phase 3 --- Request classification and scope

Improve the request pipeline so that it can:

1.  Determine whether the request belongs to a supported HCM module.
2.  Identify the likely module and intent/operation.
3.  Assign a complexity category using lightweight rules/configuration
    initially.
4.  Return an explicit `out_of_scope`, `needs_clarification`, or
    `unsupported_intent` result when appropriate.

Initial module scope:

-   HR policies and employee information
-   Leave management
-   Attendance
-   Payroll
-   Finance/reimbursements/expenses

Do not rely only on keyword matching. Use the existing classifier or
intent mechanism if one exists. Keep rules concise and testable. Similar
phrasings should map to the same intent. If confidence is low or the
request is ambiguous, ask a clarification question rather than guessing
a price or executing a sensitive operation.

The classifier is not an authorization mechanism. Authorization must be
enforced independently on the server.

## Phase 4 --- Credit lifecycle and safe charging

Integrate pricing with the existing credit workflow:

1.  Resolve authenticated employee and company context on the server.
2.  Validate scope and classify the request.
3.  Check that the employee and company are active and authorized for
    the requested module/operation.
4.  Calculate the predefined credit price.
5.  Check available employee and company balances according to the
    existing allocation model.
6.  Reserve or deduct credits safely before billable execution, using
    the project's existing transaction/atomic-update capabilities.
7.  Execute the request.
8.  Finalize the charge and record the outcome. If execution fails,
    apply a documented refund/release policy.
9.  Record a usage event and, when an LLM is called, record
    provider/model/token/cost metadata separately.

Prevent concurrent requests from spending the same available credits.
Use atomic updates or database transactions where supported. If the
current mock backend cannot guarantee atomicity, clearly document this
limitation and implement the safest available mock behavior without
claiming production-grade concurrency safety.

Each usage/credit transaction should capture, where supported:

-   Unique transaction/request ID
-   Company ID and employee ID
-   Intent, module, and complexity
-   Customer credits charged
-   Status (reserved, completed, failed, refunded, or equivalent)
-   Timestamp
-   Provider/model and token/cost metadata when applicable

Never store secrets or sensitive prompt content unnecessarily in usage
logs.

## Phase 5 --- Authorization and tenant isolation

Verify that:

-   Employees can only spend their own assigned credits.
-   Company administrators can distribute credits only within their own
    company's available balance.
-   A company cannot read or modify another company's balances,
    employees, transactions, or usage.
-   Module and operation permissions are checked server-side.
-   Sensitive payroll/employee data is filtered by the authenticated
    user's role and scope.

Do not treat an employee's request text or tool arguments as proof of
identity or permission.

## Phase 6 --- Tests required

Add or update tests using the project's existing test framework. At
minimum cover:

### Pricing and classification

-   Known simple, standard, and complex intents map to configured
    prices.
-   Equivalent phrasings map to the same intent where supported.
-   Out-of-scope requests are rejected without a deduction.
-   Unknown or ambiguous intents do not receive an automatic charge.
-   Changing a configured price changes the calculated price without
    editing routing logic.

### Credit balances

-   Sufficient balance permits a request.
-   Insufficient balance blocks execution.
-   Employee cannot exceed their allocation.
-   HR/admin cannot distribute more than the company's available
    balance.
-   Failed execution follows the documented refund/release policy.
-   Repeated or retried requests do not accidentally double-charge where
    idempotency is supported.

### Security

-   Company A cannot access Company B data or balances.
-   An employee cannot spend another employee's credits.
-   Client-supplied IDs, roles, prices, and complexity values cannot
    override server-side values.
-   Unauthorized module operations are blocked.

### Regression

-   Existing credit allocation, distribution, balance display, and
    history behavior continue to work.

Run the relevant tests and report exact results. Do not claim tests pass
unless they were actually run.

## Expected deliverables

1.  A short summary of the existing credit implementation and identified
    gaps.
2.  A focused implementation plan.
3.  Updated code that extends the existing credit system.
4.  Centralized fixed-pricing configuration.
5.  Classification/scope integration with safe fallback behavior.
6.  Tests for pricing, balance handling, tenant isolation, and
    regressions.
7.  A concise README or implementation note describing:
    -   How to change credit prices
    -   How to add a new intent/operation
    -   When credits are reserved/deducted/refunded
    -   What provider-cost data is tracked separately
    -   Known limitations of mock storage

## Definition of done

The work is complete only when the existing credit system remains
functional, supported HCM requests receive configured fixed prices,
out-of-scope/unauthorized requests are not charged or executed, balance
rules are enforced, provider costs remain separate, and relevant tests
have been run.

Work incrementally. Before editing, inspect the codebase. After editing,
summarize changed files, key decisions, tests run, and any remaining
risks. Do not rewrite unrelated parts of the application.
