# MobiPine HMS Procedure Department Tabs (`mp_hms_procedure_tabs_ext`)

Splits the single **Procedure** department of the HMS Department report into four
departments. It depends on `mp_hms_dept_report_ext` and does not edit
`mp_finance_insights_ext`.

| Department | Code | How a line reaches it |
|---|---|---|
| Dental Procedure | `dental_procedure` | Product category `All / Services / Dental` (children included) |
| Dermatology / Aesthetic Procedure | `dermatology_procedure` | Product category `All / Services / Dermatology` |
| General Procedures | `procedure` | The existing Procedure department, renamed; still owns the `procedure` HMS source type and Hospital Invoice Type |
| Optical Procedures | `optical_procedure` | Product category `All / Services / Optical` |

The report checks product category before the line's HMS source type, so the three
category tabs take their lines first and General Procedures keeps everything else
that is a procedure. A dental line with no source type and no Hospital Invoice
Type is therefore placed in Dental Procedure instead of Unallocated.

Only service categories are mapped. `All / Products / Dental` is deliberately left
unmapped: dental consumables sold through the pharmacy stay in Pharmacy.

## Configuration

The hook maps categories by their full names when the module is installed. If a
category does not exist yet, that department stays empty until the category is
created. To apply the mapping afterwards, run
`mp_hms_procedure_tabs_ext.hooks.configure_procedure_tabs(env)` from `odoo shell`
or from a migration; it is idempotent.

The split uses the report's default `line` strategy. With the `header` or
`product_type` strategy the report ignores product categories, so the four tabs
behave like the rest of the report under that strategy.

Optical Procedures is present even when it has no revenue, because
`mp_hms_dept_report_ext` shows every department at 0.

## Uninstall

The three added departments are removed. The existing department is renamed back
to the name it had before installation (stored in an `ir.config_parameter`).
Invoices and accounting data are never touched.

## Tests

```bash
odoo -d <database> -i mp_hms_procedure_tabs_ext \
     --test-tags /mp_hms_procedure_tabs_ext --stop-after-init
```
