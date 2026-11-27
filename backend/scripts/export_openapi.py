"""Print the API's OpenAPI schema. The frontend generates its types from it: npm run gen:api."""

import json

from app.main import app

print(json.dumps(app.openapi(), indent=2))
