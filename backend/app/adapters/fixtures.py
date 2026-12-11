"""Synthetic source fixture data; never a live connector."""

FIXTURES = [
    (
        "handbook",
        "Team handbook",
        "Welcome to the team. Our core working hours are 10am to 4pm. "
        "Team members work remotely on Wednesdays and Fridays. Annual leave requests must be submitted "
        "at least two weeks ahead and approved by your manager.",
        {"alice", "bob", "admin"},
    ),
    (
        "purchasing",
        "Purchasing policy",
        "Purchases below $500 require manager approval. "
        "Purchases of $500 or more require finance approval before placing an order. "
        "Submit the purchase request in the procurement portal with a business justification. "
        "Reimbursement claims are due within 30 days of the expense.",
        {"alice", "bob"},
    ),
    (
        "engineering",
        "Engineering playbook",
        "All production changes need a reviewed pull request. "
        "Run the security and integration test suites before merging. Deployments happen on Tuesdays "
        "and Thursdays. The on-call engineer monitors each release for 30 minutes. "
        "Rollback immediately if the error rate doubles.",
        {"alice"},
    ),
    (
        "budget",
        "Confidential budget plan",
        "The confidential expansion budget is $250,000. "
        "This budget plan is accessible only to Alice in the demo workspace.",
        {"alice"},
    ),
]
