# -*- coding: utf-8 -*-
"""Configuration for the four procedure departments.

The report resolves a line by product category first, then by the line's HMS
source type, then by the invoice's Invoice Source, then (through
mp_hms_dept_report_ext) by the invoice's Hospital Invoice Type.

Only service categories are mapped. Mapping All / Products / Dental would pull
dental consumables sold through the pharmacy into Dental Procedure; those are
pharmacy revenue, not procedures.
"""
import logging

from odoo import Command

_logger = logging.getLogger(__name__)

PROCEDURE_CODE = 'procedure'
GENERAL_NAME = 'General Procedures'
ORIGINAL_NAME_PARAM = 'mp_hms_procedure_tabs_ext.original_procedure_name'

# Department code -> exact product-category path(s). Child categories follow
# through the report's child_of lookup.
CATEGORY_MAP = {
    'dental_procedure': ('All / Services / Dental',),
    'dermatology_procedure': ('All / Services / Dermatology',),
    'optical_procedure': ('All / Services / Optical',),
}


def _find_department(env, code):
    return env['mp.hms.department'].with_context(active_test=False).search(
        [('code', '=', code)], limit=1)


def _rename_procedure_to_general(env):
    """Rename the existing Procedure department, keeping its code and links."""
    dept = _find_department(env, PROCEDURE_CODE)
    if not dept:
        _logger.warning(
            "Procedure department (code 'procedure') not found; the General "
            "Procedures tab cannot be created.")
        return None
    params = env['ir.config_parameter'].sudo()
    if not params.get_param(ORIGINAL_NAME_PARAM):
        params.set_param(ORIGINAL_NAME_PARAM, dept.name or 'Procedure')
    if dept.name != GENERAL_NAME:
        dept.write({'name': GENERAL_NAME})
    return dept


def _restore_procedure_name(env):
    """Undo the rename on uninstall, using the name stored at install time."""
    dept = _find_department(env, PROCEDURE_CODE)
    params = env['ir.config_parameter'].sudo()
    original = params.get_param(ORIGINAL_NAME_PARAM)
    if dept and dept.name == GENERAL_NAME:
        dept.write({'name': original or 'Procedure'})
    if original:
        params.search([('key', '=', ORIGINAL_NAME_PARAM)]).unlink()


def _ensure_general_source(env, dept):
    """Make sure the General tab still catches 'procedure' lines.

    The original department already has this source type. It is only added when
    nothing else owns it, so the model's duplicate-source constraint stays happy.
    """
    if 'procedure' in dept._source_type_list():
        return
    owners = env['mp.hms.department'].with_context(active_test=False).search(
        [('id', '!=', dept.id), ('active', '=', True)]).filtered(
        lambda other: 'procedure' in other._source_type_list())
    if owners:
        _logger.warning(
            "HMS source type 'procedure' already belongs to %s; General "
            "Procedures will not receive procedure lines.", owners[0].name)
        return
    dept.source_types = ','.join(dept._source_type_list() + ['procedure'])


def _ensure_general_invoice_type(env, dept):
    """Keep the Hospital Invoice Type fallback that placed procedure lines."""
    allowed = {key for key, _label in
               env['account.move']._fields['hospital_invoice_type']._description_selection(env)}
    if 'procedure' not in allowed or 'procedure' in dept._invoice_type_list():
        return
    owners = env['mp.hms.department'].with_context(active_test=False).search(
        [('id', '!=', dept.id), ('active', '=', True)]).filtered(
        lambda other: 'procedure' in other._invoice_type_list())
    if owners:
        _logger.warning(
            "Hospital Invoice Type 'procedure' already belongs to %s; General "
            "Procedures will not receive its fallback lines.", owners[0].name)
        return
    dept.invoice_types = ','.join(dept._invoice_type_list() + ['procedure'])


def _find_category(env, complete_name):
    category = env['product.category'].search([('complete_name', '=', complete_name)], limit=1)
    if not category:
        category = env['product.category'].search(
            [('complete_name', '=ilike', complete_name)], limit=1)
    return category


def _map_categories(env):
    for code, names in CATEGORY_MAP.items():
        dept = _find_department(env, code)
        if not dept:
            _logger.warning("Department %s not found; its category is not mapped.", code)
            continue
        for name in names:
            category = _find_category(env, name)
            if not category:
                _logger.info(
                    "Product category %s not found; %s stays empty until it is created.",
                    name, code)
                continue
            owners = env['mp.hms.department'].with_context(active_test=False).search(
                [('id', '!=', dept.id), ('category_ids', 'in', category.ids)])
            if owners:
                _logger.warning(
                    "Product category %s already belongs to %s; not moving it to %s.",
                    name, owners[0].name, code)
                continue
            if category not in dept.category_ids:
                dept.write({'category_ids': [Command.link(category.id)]})


def configure_procedure_tabs(env):
    """Idempotent: safe to call on install and from tests or a migration."""
    general = _rename_procedure_to_general(env)
    if general:
        _ensure_general_source(env, general)
        _ensure_general_invoice_type(env, general)
    _map_categories(env)


def post_init_hook(env):
    configure_procedure_tabs(env)


def uninstall_hook(env):
    _restore_procedure_name(env)
