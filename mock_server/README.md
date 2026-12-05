# Mock Server

Small fake HCM backend for local authentication tests.

## Run

From the project root:

```bash
uvicorn mock_server.main:app --reload --port 8001
```

`GET /me` accepts these bearer tokens:

- `employee`
- `credit-manager`
- `credit-manager:<company-id>` for any registered mock company
- `employee:<employee-id>` for any registered mock employee
- `product-owner`

The `expired` token and every unknown token return `401`.
