# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from datetime import datetime


class kmn_account_type(models.Model):
    _name = 'kmn.account.type'
    _description = "kMyMoney Accounts Type"
    
    name=fields.Char('Type de compte', required=True, index=True)


class kmn_accounts(models.Model):
    _name = 'kmn.accounts'
    _description = "kMyMoney Accounts"
    _order = "name"
    
    def _bal_solde(self):
        for obj in self:
            if not obj._origin.id:  # enregistrement pas encore créé (NewId)
                obj.bal_solde = 0.0
                continue
            self.env.cr.execute("select sum(value) from kmn_account_move where account1_id=%s", (obj._origin.id,))
            x1 = self.env.cr.fetchone()[0] or 0.0
            self.env.cr.execute("select sum(value) from kmn_account_move where account2_id=%s", (obj._origin.id,))
            x2 = self.env.cr.fetchone()[0] or 0.0
            obj.bal_solde=x2-x1


    def _nb(self):
        for obj in self:
            if not obj._origin.id:  # enregistrement pas encore créé (NewId)
                obj.nb = 0
                continue
            self.env.cr.execute("""
                select count(*) 
                from kmn_account_move 
                where (account1_id=%s or account2_id=%s)""", (obj._origin.id, obj._origin.id))
            x = self.env.cr.fetchone()[0] or 0.0
            obj.nb=x


    def _percent_all_account(self):
        for obj in self:
            if obj.solde_all_account:
                obj.percent_all_account = 100 * obj.bal_solde / obj.solde_all_account
            else:
                obj.percent_all_account = 0.0


    def _solde_all_account(self):
        # Solde cumulé des comptes bancaires (comptes avec une institution),
        # identique pour tous les comptes : calculé une seule fois
        self.env.cr.execute("""
            select sum(value)
            from kmn_account_move ac inner join kmn_accounts a on ac.account1_id=a.id
            where a.institution_id is not null """)
        x1 = self.env.cr.fetchone()[0] or 0.0
        self.env.cr.execute("""
            select sum(value)
            from kmn_account_move ac inner join kmn_accounts a on ac.account2_id=a.id
            where a.institution_id is not null """)
        x2 = self.env.cr.fetchone()[0] or 0.0
        for obj in self:
            obj.solde_all_account=x2-x1


    name                = fields.Char('Nom', required=True, index=True)
    institution_id      = fields.Many2one('res.partner', 'Institution', index=True)
    parent_id           = fields.Many2one('kmn.accounts', 'Compte parent', index=True)
    account_number      = fields.Char('N° de compte', index=True)
    account_type_id     = fields.Many2one('kmn.account.type', 'Type', index=True)
    bal_solde           = fields.Float("Solde"                    , compute=_bal_solde)
    last_post_date      = fields.Date('Date dernier mouvement')
    active              = fields.Boolean('Actif', default=True, index=True)
    solde_all_account   = fields.Float("Solde de tous les comptes", compute=_solde_all_account)
    percent_all_account = fields.Float("Part sur ce compte"       , compute=_percent_all_account)
    nb                  = fields.Integer("Nombre d'opérations"    , compute=_nb)


    def operations_compte_action(self):
        for obj in self:
            list_view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id
            pivot_view_id = self.env.ref('is_kmymoney20.kmn_account_move_pivot_view').id
            graph_view_id = self.env.ref('is_kmymoney20.kmn_account_move_graph_view').id
            return {
                'name': obj.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'list',
                'domain' : ['|',('account1_id','=',obj.id),('account2_id','=',obj.id)],
                'views': [
                    [list_view_id, "list"],
                    [pivot_view_id, "pivot"],
                    [graph_view_id, "graph"]
                ],
            }


    def graph_compte_action(self):
        for obj in self:
            list_view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id
            pivot_view_id = self.env.ref('is_kmymoney20.kmn_account_move_pivot_view').id
            graph_view_id = self.env.ref('is_kmymoney20.kmn_account_move_graph_view').id
            return {
                'name': obj.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'graph',
                'domain' : ['|',('account1_id','=',obj.id),('account2_id','=',obj.id)],
                'views': [
                    [graph_view_id, "graph"],
                    [list_view_id, "list"],
                    [pivot_view_id, "pivot"]
                ],
            }


class kmn_account_move(models.Model):
    _name = 'kmn.account.move'
    _description = "kMyMoney Accounts Move"
    
    _order='post_date desc, id desc'
    

    def action_valide_state(self):
        self.state='valide'
        return True


    def action_dupliquer(self):
        context = self.env.context
        for obj in self:
            vals = {
                'payee_id': obj.payee_id.id,
                'value': obj.value,
                'memo': obj.memo,
                'account1_id': obj.account1_id.id,
                'account2_id': obj.account2_id.id,
                'post_date': obj.post_date,
                'state': 'brouillon',
            }
            self.env['kmn.account.move'].create(vals)

        if "active_id" in context:
            action = self.env.ref('is_kmymoney20.kmn_account_move_action').sudo().read()[0]
            action["context"] = context
            return action
        return True


    def action_affiche_compte(self):
        context = self.env.context
        if "active_id" in context:
            for obj in self:
                account_id=obj.account2_id.id
                if account_id==context["active_id"]:
                    account_id=obj.account1_id.id

                return {
                    'name': _('Compte'),
                    'res_model': 'kmn.accounts',
                    'type': 'ir.actions.act_window',
                    'view_mode': 'form',
                    'res_id':  account_id,
                }


    def action_detail_mouvement(self):
        context=self.env.context
        if "active_id" in context:
            for obj in self:
                account_id=obj.account2_id.id
                if account_id==context["active_id"]:
                    account_id=obj.account1_id.id
                return {
                    'name': _('Détail du mouvement'),
                    'res_model': 'kmn.account.move',
                    'type': 'ir.actions.act_window',
                    'view_mode': 'form',
                    'res_id':  obj.id,
                }

 

    def action_operations_compte(self):
        context=self.env.context
        active_id=False
        if 'active_id' in context:
            active_id=context["active_id"]
        for obj in self:
            list_view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id 
            pivot_view_id = self.env.ref('is_kmymoney20.kmn_account_move_pivot_view').id 
            return {
                'name': obj.account_id.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'list,pivot',
                'domain' : ['|',('account2_id','=',obj.account_id.id),('account1_id','=',obj.account_id.id)],
                'context':{
                    'active_id' : active_id
                },
                'views': [
                    [list_view_id, "list"],
                    [pivot_view_id, "pivot"]
                ],
            }


    def action_operations_tiers(self):
        for obj in self:
            view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id
            return {
                'name': obj.payee_id.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'list',
                'domain' : [('payee_id','=',obj.payee_id.id)],
                'view_id': view_id,
            }


    def action_graph_compte(self):
        context=self.env.context
        active_id=False
        if 'active_id' in context:
            active_id=context["active_id"]
        for obj in self:
            list_view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id
            pivot_view_id = self.env.ref('is_kmymoney20.kmn_account_move_pivot_view').id
            graph_view_id = self.env.ref('is_kmymoney20.kmn_account_move_graph_view').id
            return {
                'name': obj.account_id.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'graph',
                'domain' : ['|',('account2_id','=',obj.account_id.id),('account1_id','=',obj.account_id.id)],
                'context':{
                    'active_id' : active_id
                },
                'views': [
                    [graph_view_id, "graph"],
                    [list_view_id, "list"],
                    [pivot_view_id, "pivot"]
                ],
            }


    def action_graph_tiers(self):
        for obj in self:
            list_view_id = self.env.ref('is_kmymoney20.kmn_account_move_tree_view_editable').id
            pivot_view_id = self.env.ref('is_kmymoney20.kmn_account_move_pivot_view').id
            graph_view_id = self.env.ref('is_kmymoney20.kmn_account_move_graph_view').id
            return {
                'name': obj.payee_id.name,
                'res_model': 'kmn.account.move',
                'type': 'ir.actions.act_window',
                'view_mode': 'graph',
                'domain' : [('payee_id','=',obj.payee_id.id)],
                'views': [
                    [graph_view_id, "graph"],
                    [list_view_id, "list"],
                    [pivot_view_id, "pivot"]
                ],
            }


    def _set_debit(self):
        context = self.env.context
        for obj in self:
            if obj.debit==0.0:
                continue
            v=-float(obj.debit)
            if "active_id" in context:
                if context["active_id"]==obj.account1_id.id:
                    v=-v
            obj.value = v


    def _debit(self):
        context = self.env.context
        for obj in self:
            v=obj.value
            if "active_id" in context:
                if context["active_id"]==obj.account1_id.id:
                    v=-v
            if(v<0):
                v=-v
            else:
                v=None
            obj.debit = v


    def _set_credit(self):
        context = self.env.context
        for obj in self:
            if obj.credit==0.0:
                continue
            v=float(obj.credit)
            if "active_id" in context:
                if context["active_id"]==obj.account1_id.id:
                    v=-v
            obj.value = v


    def _credit(self):
        context = self.env.context
        for obj in self:
            v=obj.value
            if "active_id" in context:
                if context["active_id"]==obj.account1_id.id:
                    v=-v
            if(v<0):
                v=None
            obj.credit = v


    def _solde(self):
        context = self.env.context
        for obj in self:
            obj.solde = 0.0
            if not obj._origin.id:  # enregistrement pas encore créé (NewId)
                continue
            if "active_id" in context:
                account_id=context["active_id"]
                self.env.cr.execute("select sum(value) from kmn_account_move where ((post_date<%s) or (post_date=%s and id<=%s)) and account1_id=%s", (obj.post_date, obj.post_date, obj._origin.id, account_id))
                x1 = self.env.cr.fetchone()[0] or 0.0
                self.env.cr.execute("select sum(value) from kmn_account_move where ((post_date<%s) or (post_date=%s and id<=%s)) and account2_id=%s", (obj.post_date, obj.post_date, obj._origin.id, account_id))
                x2 = self.env.cr.fetchone()[0] or 0.0
                solde = x2-x1
                obj.solde = solde


    def _account_id(self):
        context = self.env.context
        for obj in self:
            v=obj.account1_id.id
            if "active_id" in context:
                if context["active_id"]==obj.account1_id.id:
                    v=obj.account2_id.id
            obj.account_id = v


    def _set_account_id(self):
        for obj in self:
            obj.account2_id=obj.account_id


    def _get_post_date(self):
        active_id = self.env.context.get("active_id")
        if not active_id:  # création hors d'un compte (menu Opérations)
            return fields.Date.context_today(self)
        account = self.env['kmn.accounts'].browse(active_id)
        return  account.last_post_date


    payee_id          = fields.Many2one('res.partner', 'Tiers', index=True)
    reconcile_date    = fields.Date('Date reconcile', index=True)
    action            = fields.Char('Action')
    reconcile_flag    = fields.Char('reconcile_flag')
    value             = fields.Float('Montant')
    debit             = fields.Float("Débit" , compute=_debit , inverse=_set_debit , readonly=False)
    credit            = fields.Float("Crédit", compute=_credit, inverse=_set_credit, readonly=False)
    solde             = fields.Float("Solde" , compute=_solde)
    memo              = fields.Text('Note')
    account1_id       = fields.Many2one('kmn.accounts', 'Compte 1', index=True)
    account2_id       = fields.Many2one('kmn.accounts', 'Compte 2', index=True)
    account_id        = fields.Many2one('kmn.accounts', 'Compte', compute=_account_id, inverse=_set_account_id, readonly=False)
    check_number      = fields.Char('check_number')
    post_date         = fields.Date('Date',default=_get_post_date, index=True)
    date_creation     = fields.Datetime('Date création'    , required=True, default=lambda self: fields.Datetime.now(), index=True)
    date_modification = fields.Datetime('Date modification', required=True, default=lambda self: fields.Datetime.now(), index=True)
    state             = fields.Selection([('brouillon', 'Brouillon'),('valide', 'Validé')], "État", readonly=True, index=True, default='brouillon')

    def _set_last_post_date(self,vals):
        context = self.env.context
        if "post_date" in vals and "active_id" in context:
            # sudo : date de saisie mémorisée sur le compte, même pour API Claude (comptes en lecture seule)
            account = self.env['kmn.accounts'].sudo().browse(context["active_id"])
            account.last_post_date=vals["post_date"]


    @api.onchange('payee_id')
    def onchange_etat(self):
        for obj in self:
            account_id = False
            if obj.payee_id.id:
                domain = [('payee_id', '=', obj.payee_id.id)]
                lines=self.env['kmn.account.move'].search(domain, order='post_date desc', limit=1)
                for line in lines:
                    account_id = line.account_id.id
            obj.account_id = account_id


    @api.model_create_multi
    def create(self, vals_list):
        context=self.env.context
        for vals in vals_list:

            self._set_last_post_date(vals)


            if context.get('active_model', False) == 'kmn.accounts' and context.get('active_id', False):
                vals.update({
                    'account1_id': context.get('active_id', False),
                })
        res = super(kmn_account_move, self).create(vals_list)
        return res


    def write(self,vals):
        vals["date_modification"]=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self._set_last_post_date(vals)

        return super(kmn_account_move, self).write(vals)



