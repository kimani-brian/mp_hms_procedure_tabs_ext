# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests import tagged

from odoo.addons.mp_finance_insights_ext.tests.hms.common import AUG, HmsDepartmentReportCommon
from odoo.addons.mp_hms_procedure_tabs_ext.hooks import (
    GENERAL_NAME, ORIGINAL_NAME_PARAM, _restore_procedure_name,
    configure_procedure_tabs,
)

TAB_CODES = ('dental_procedure', 'dermatology_procedure', 'procedure', 'optical_procedure')


@tagged('post_install', '-at_install')
class TestProcedureTabs(HmsDepartmentReportCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.mp_hms_report_start_date = False
        cls.company.mp_hms_department_strategy = 'line'

        cls.dept_dental = cls.env.ref(
            'mp_hms_procedure_tabs_ext.hms_department_dental_procedure')
        cls.dept_dermatology = cls.env.ref(
            'mp_hms_procedure_tabs_ext.hms_department_dermatology_procedure')
        cls.dept_optical = cls.env.ref(
            'mp_hms_procedure_tabs_ext.hms_department_optical_procedure')
        cls.dept_general = cls.env['mp.hms.department'].search(
            [('code', '=', 'procedure')], limit=1)

        cls.cat_dental = cls._category_path('All / Services / Dental')
        cls.cat_dermatology = cls._category_path('All / Services / Dermatology')
        cls.cat_optical = cls._category_path('All / Services / Optical')
        cls.cat_products_dental = cls._category_path('All / Products / Dental')

        # The install hook maps categories that exist at install time. Create the
        # paths first on a database that did not have them, then map again.
        configure_procedure_tabs(cls.env)

        cls.p_dental = cls._hms_product(
            'HMS test dental procedure', cls.cat_dental, 'procedure')
        cls.p_dermatology = cls._hms_product(
            'HMS test dermatology procedure', cls.cat_dermatology, 'procedure')
        cls.p_optical = cls._hms_product(
            'HMS test optical procedure', cls.cat_optical, 'procedure')
        cls.p_general = cls._hms_product(
            'HMS test general procedure', cls.cat_unmapped, 'procedure')
        cls.p_dental_product = cls._hms_product(
            'HMS test dental consumable', cls.cat_products_dental, 'medicament')

    @classmethod
    def _category_path(cls, complete_name):
        """Return the category at `complete_name`, creating the path if needed."""
        parent = cls.env['product.category']
        for part in complete_name.split(' / '):
            parent = cls.env['product.category'].search([
                ('name', '=', part),
                ('parent_id', '=', parent.id if parent else False),
            ], limit=1) or cls.env['product.category'].create({
                'name': part,
                'parent_id': parent.id if parent else False,
            })
        return parent

    def _department_moves(self, department, **options):
        opts = dict(AUG, company_ids=[self.company.id])
        opts.update(options)
        action = self.env['mp.hms.department.report'].with_user(self.user).with_context(
            allowed_company_ids=[self.company.id, self.company_2.id],
        ).get_department_invoices_action(opts, department)
        self.assertEqual(action['res_model'], 'account.move')
        return set(action['domain'][0][2]), action

    # ------------------------------------------------------------- setup

    def test_four_departments_exist(self):
        expected = {
            'dental_procedure': 'Dental Procedure',
            'dermatology_procedure': 'Dermatology / Aesthetic Procedure',
            'procedure': GENERAL_NAME,
            'optical_procedure': 'Optical Procedures',
        }
        for code, name in expected.items():
            dept = self.env['mp.hms.department'].search([('code', '=', code)], limit=1)
            self.assertTrue(dept, "Missing department %s" % code)
            self.assertEqual(dept.name, name)
            self.assertTrue(dept.active)
        self.assertIn('procedure', self.dept_general._source_type_list())
        self.assertIn('procedure', self.dept_general._invoice_type_list())

    def test_service_categories_are_mapped(self):
        for dept, category in (
                (self.dept_dental, self.cat_dental),
                (self.dept_dermatology, self.cat_dermatology),
                (self.dept_optical, self.cat_optical)):
            self.assertIn(category, dept.category_ids, dept.code)

    def test_dental_consumables_are_not_mapped_to_dental_procedure(self):
        self.assertNotIn(self.cat_products_dental, self.dept_dental.category_ids)

    def test_configuration_is_idempotent(self):
        def snapshot():
            departments = self.env['mp.hms.department'].with_context(
                active_test=False).search([])
            return {d.code: set(d.category_ids.ids) for d in departments}

        before = snapshot()
        configure_procedure_tabs(self.env)
        self.assertEqual(snapshot(), before)

    def test_category_already_owned_by_another_department_is_not_stolen(self):
        self.dept_dental.category_ids = [Command.unlink(self.cat_dental.id)]
        self.dept_pharmacy.category_ids = [Command.link(self.cat_dental.id)]
        configure_procedure_tabs(self.env)
        self.assertIn(self.cat_dental, self.dept_pharmacy.category_ids)
        self.assertNotIn(self.cat_dental, self.dept_dental.category_ids)

    def test_uninstall_restores_the_original_procedure_name(self):
        original = self.env['ir.config_parameter'].sudo().get_param(ORIGINAL_NAME_PARAM)
        _restore_procedure_name(self.env)
        self.assertEqual(self.dept_general.name, original or 'Procedure')
        configure_procedure_tabs(self.env)
        self.assertEqual(self.dept_general.name, GENERAL_NAME)

    # -------------------------------------------------------- placement

    def test_dental_procedure_goes_to_the_dental_tab(self):
        self._move([self._line(self.p_dental, 100.0, source='procedure')])
        data = self._report()
        self.assertEqual(self._row(data, 'dental_procedure')['net'], 100.0)
        self.assertEqual(self._row(data, 'procedure')['net'], 0.0)

    def test_dental_line_without_source_is_still_placed_by_category(self):
        self._move([self._line(self.p_dental, 80.0)])
        data = self._report()
        self.assertEqual(self._row(data, 'dental_procedure')['net'], 80.0)
        self.assertIsNone(self._row(data, 'unallocated'))

    def test_dermatology_procedure_goes_to_the_dermatology_tab(self):
        self._move([self._line(self.p_dermatology, 120.0, source='procedure')])
        data = self._report()
        self.assertEqual(self._row(data, 'dermatology_procedure')['net'], 120.0)
        self.assertEqual(self._row(data, 'procedure')['net'], 0.0)

    def test_optical_procedure_goes_to_the_optical_tab(self):
        self._move([self._line(self.p_optical, 60.0, source='procedure')])
        data = self._report()
        self.assertEqual(self._row(data, 'optical_procedure')['net'], 60.0)
        self.assertEqual(self._row(data, 'procedure')['net'], 0.0)

    def test_any_other_procedure_stays_in_general_procedures(self):
        self._move([self._line(self.p_general, 70.0, source='procedure')])
        data = self._report()
        self.assertEqual(self._row(data, 'procedure')['net'], 70.0)

    def test_dental_consumable_keeps_its_pharmacy_department(self):
        self._move([self._line(self.p_dental_product, 50.0, source='prescription')])
        data = self._report()
        self.assertEqual(self._row(data, 'pharmacy')['net'], 50.0)
        self.assertEqual(self._row(data, 'dental_procedure')['net'], 0.0)

    def test_total_is_the_sum_of_the_four_tabs(self):
        self._move([
            self._line(self.p_dental, 10.0, source='procedure'),
            self._line(self.p_dermatology, 20.0, source='procedure'),
            self._line(self.p_optical, 30.0, source='procedure'),
            self._line(self.p_general, 40.0, source='procedure'),
        ])
        data = self._report()
        four = sum(self._row(data, code)['net'] for code in TAB_CODES)
        self.assertEqual(four, 100.0)
        self.assertEqual(four, data['totals']['net'])

    # ------------------------------------------------ every tab is present

    def test_zero_departments_are_still_shown(self):
        self._move([self._line(self.p_lab, 100.0)])
        data = self._report()
        codes = set(self.env['mp.hms.department'].search([]).mapped('code'))
        self.assertEqual({b['key'] for b in data['boxes']}, codes)
        for code in TAB_CODES:
            self.assertIsNotNone(self._row(data, code))
            self.assertEqual(self._row(data, code)['net'], 0.0)

    # ------------------------------------------------ invoices behind a tab

    def test_invoice_action_agrees_with_each_tab(self):
        move = self._move([
            self._line(self.p_dental, 10.0, source='procedure'),
            self._line(self.p_dermatology, 20.0, source='procedure'),
            self._line(self.p_optical, 30.0, source='procedure'),
            self._line(self.p_general, 40.0, source='procedure'),
        ])
        data = self._report()
        for code in TAB_CODES:
            ids, action = self._department_moves(code)
            self.assertEqual(ids, {move.id}, code)
            self.assertEqual(len(ids), self._row(data, code)['invoice_count'], code)
            self.assertIn(self._row(data, code)['name'], action['name'])

    def test_optical_tab_opens_an_empty_list_when_it_has_no_invoices(self):
        self._move([self._line(self.p_lab, 100.0)])
        ids, action = self._department_moves('optical_procedure')
        self.assertEqual(ids, set())
        self.assertIn('Optical Procedures', action['name'])
