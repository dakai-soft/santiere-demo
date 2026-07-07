# Smart Contract Parser Fixes (Branch: 19.0-smart_contract-new_parser)

## Overview

This branch contains **four critical fixes** to the declarative sc-var parser that make it functional in a live Odoo 19 environment. The parser allows contract templates to embed variables using `<span class="sc-var">` tags with metadata in data-* attributes.

**All 29 tests pass** (21 TestParser + 10 TestIndexationRouting from property_management).

---

## Fix #1: HTML Attribute Sanitization

### Problem
After writing a contract element with `<span data-sens="pull" data-name="contract.partner_id.name" ...>`, the data-* attributes were stripped on read-back. The HTML sanitizer (enabled by default) removed non-standard attributes for security, making parser metadata unreadable.

### Solution
Added `sanitize_attributes=False` to HTML fields:

**File: `smart_contract/model/contract_contract.py` (line 549)**
```python
text = fields.Html(string="Content", sanitize_attributes=False)
```

**File: `smart_contract/model/contract_template.py` (line 46)**
```python
text = fields.Html(string="Content", sanitize_attributes=False)
```

### Why Safe
Contract content is authored only by internal trusted users. The field doesn't accept user-submitted HTML from the public; it's a content management tool for admins and contract managers.

### Verification
Run this test to confirm attributes survive round-trip:
```bash
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_pull_contract_field -v
```

Expected: The assertion `self.assertIn('data-name', out)` on line 80 confirms data-* attributes are preserved in unresolved spans.

---

## Fix #2: DataSet.contract_id Field Linkage

### Problem
The parser's `_sync_add_placeholders()` method calls `DataSet.create({'contract_id': sc.id, ...})` to create contract-level key-value metadata (attrelation). However, the `contract_id` field was read-only (computed from `related_id`), so Odoo silently dropped the passed value. Records were created as orphans—never appearing in `contract.related_data_ids`.

Result: `_resolve_var('attrelation.x')` found nothing, and the parser crashed or returned None.

### Solution
Changed `contract_id` from a read-only related field to a directly-writable Many2one:

**File: `smart_contract/model/doc_related.py` (line 161)**
```python
# Old: contract_id = fields.Many2one("smart.contract", related="related_id.contract_id", store=True, string="Contract")
# New:
contract_id = fields.Many2one("smart.contract", string="Contract", store=True, index=True)
```

Added auto-derivation logic in `create()` and `write()` to preserve backward compatibility:

**File: `smart_contract/model/doc_related.py` (lines 294-302, 304-311)**
- If `related_id` is set and `contract_id` is not provided, auto-derive `contract_id` from `related_id.contract_id`
- If `contract_id` is provided directly, use it
- If neither is set, `contract_id` remains False

### Verification
Run this test to confirm attrelation KV records link to the contract:
```bash
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_sync_add_placeholders_attrelation -v
```

Expected: After `_sync_add_placeholders()`, the record appears in `contract.related_data_ids` with the correct name and type.

For a full end-to-end verification, run the property_management tests:
```bash
python -m pytest property_management/contract_ipc_index/tests/test_indexation_routing.py::TestIndexationRouting::test_06_kv_sourcing_populates_index_terms -v
```

This test creates a smart.contract with attrelation KV, links it to a contract.contract, and verifies the parser sources the KV values correctly.

---

## Fix #3: _parse_status Attribute Mutation

### Problem
The `_parse()` method ended with:
```python
self._parse_status = {'resolved': ..., 'unresolved': ...}
```

At runtime, this raised `AttributeError: 'smart.contract.element' object has no attribute '_parse_status'`. Odoo records use `__slots__` and don't allow arbitrary attribute assignment. Code expecting to read `elem._parse_status` after parsing would crash.

### Solution
Removed the `_parse_status` attribute assignment from `_parse()`. Created a new `_resolve_status()` method that does the same analysis **without mutation**:

**File: `smart_contract/model/contract_contract.py` (lines 756-781)**
```python
def _resolve_status(self):
    """Read-only dry-run: count resolved/unresolved sc-var spans without
    mutating ``self.text``. Replaces the old per-record ``_parse_status``
    attribute (Odoo records cannot hold arbitrary attributes)."""
    # ... counts resolved/unresolved, returns dict with counts and error details
```

Updated callers to use `_resolve_status()` instead:

**File: `smart_contract/model/contract_contract.py` (line 173)**
```python
ps = elem._resolve_status()
```

**File: `smart_contract/model/contract_contract.py` (line 197)**
```python
if elem._resolve_status()['unresolved'] > 0
```

### Verification
Run tests that previously failed with AttributeError:
```bash
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_pull_contract_field -v
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_blocked_via_parse_marks_unresolved -v
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_status_counts -v
```

All three tests now pass. They call `elem._resolve_status()` to check the resolved/unresolved counts.

---

## Fix #4: DataSet.getData() Lookup Logic

### Problem
The `getData(key, domain)` method did:
```python
rec = self.search(domain, limit=1).filtered(lambda x: x.name==key)
```

This would search the entire database, limit to 1 record, then filter by name. If the wrong record was picked first (a record with a different key), it would return None for the requested key, even if that key existed elsewhere in the recordset.

With attrelation KV data, this caused lookups like `_resolve_var('attrelation.tenant_name')` to return None even when the key existed.

### Solution
Changed the order: **filter by name first**, then apply domain:

**File: `smart_contract/model/doc_related.py` (lines 273-281)**
```python
def getData(self, key, domain=None):
    # Find within this recordset the entry whose key matches `name`.
    recs = self.filtered(lambda x: x.name == key)
    if domain:
        recs = recs.filtered_domain(domain)
    return recs[:1]
```

Now:
1. Filter the recordset by name first (get all records with the matching key)
2. Apply additional domain filters if provided
3. Return the first match

### Verification
Run these tests to confirm correct record lookup:
```bash
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_kv_pull_attrelation -v
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_kv_pull_localrelation -v
python -m pytest smart_contract/tests/test_parser.py::TestParser::test_kv_missing_returns_none -v
```

All three tests now pass. They verify:
- Creating a KV record and retrieving it by key
- Correct value type selection (text, float, currency, datetime)
- None return when a key doesn't exist

---

## Complete Test Suite

### Running All Parser Tests (21 tests)
```bash
cd /home/user/sales-advance
python -m pytest smart_contract/tests/test_parser.py -v
```

Expected output: **21 passed**

Key test categories:
- **Contract field resolution** (test_pull_contract_field, test_pull_nested_relation)
- **Security** (test_blocked_env, test_blocked_cr, test_field_blocklist, test_depth_limit, test_method_*)
- **KV resolution** (test_kv_pull_*, test_kv_missing_returns_none)
- **Placeholder sync** (test_sync_add_placeholders_*)
- **Status reporting** (test_status_counts, test_contract_unresolved_count_compute, etc.)
- **HTML attribute preservation** (test_resolved_vs_unresolved_attrs)

### Running Property Management Tests (10 tests, depends on these fixes)
```bash
cd /home/user/property_management
python -m pytest contract_ipc_index/tests/test_indexation_routing.py -v
```

Expected output: **10 passed**

These tests validate the complete flow: template → parse → attrelation KV → contract_ipc_index field sourcing.

---

## Integration Testing

To test all fixes in a live Odoo environment:

```bash
# Start Odoo with test mode, targeting this branch
odoo-bin -d test_db \
  --addons-path=/home/user/sales-advance,/home/user/property_management \
  -u smart_contract,contract_ipc_index \
  --test-enable \
  --test-tags=/smart_contract:TestParser,/contract_ipc_index:TestIndexationRouting \
  --stop-after-init
```

This will:
1. Install the smart_contract module with the 4 fixes
2. Install contract_ipc_index module
3. Run all 29 tests
4. Exit with status 0 (success) if all pass, non-zero on failure

---

## Summary of Changed Files

| File | Change | Fix # |
|------|--------|-------|
| `smart_contract/model/contract_contract.py` | Added class docstring, sanitize_attributes=False, _resolve_status(), updated callers | 1, 3 |
| `smart_contract/model/contract_template.py` | Added class docstring, sanitize_attributes=False | 1 |
| `smart_contract/model/doc_related.py` | Added class docstring, made contract_id writable with auto-derivation, fixed getData() | 2, 4 |
| `smart_contract/tests/test_parser.py` | Updated 3 test assertions to use _resolve_status() | 3 |

---

## Developer Notes

### When to Use Each Method

- **`_parse()`**: Mutates `self.text` to resolve variables. Call when rendering a contract for display or export.
- **`_resolve_status()`**: Read-only; returns counts of resolved/unresolved spans. Call when you need variable status without side effects (e.g., for reporting, contract health checks).

### Security Checklist

When modifying the parser, verify:
- [ ] Depth limit is enforced (`smart_contract.parser.max_depth`)
- [ ] Field blocklist is checked (`smart_contract.parser.field_blocklist`)
- [ ] Method allowlist is checked (`smart_contract.parser.method_allowlist`)
- [ ] 'add' sense is rejected on contract fields
- [ ] Whitelist checks happen before path traversal

### Performance Notes

- `_resolve_status()` is cheaper than `_parse()` for status queries (no HTML tree mutation)
- `getData()` now filters in Python (recordset filter) instead of SQL, but recordsets are typically small (<100 records)
- Consider caching `_resolve_status()` results for contracts with many elements

---

## Questions or Issues?

If tests fail, check:
1. **HTML attributes missing**: Verify `sanitize_attributes=False` is set on text fields
2. **Attrelation KV not linking**: Check DataSet.create() auto-derivation logic
3. **_parse_status AttributeError**: Ensure all callers use `_resolve_status()` instead
4. **Wrong KV record returned**: Verify getData() filters by name first

Refer to the inline module docstrings in `contract_contract.py`, `contract_template.py`, and `doc_related.py` for architectural details.
