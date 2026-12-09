from odoo import models, fields, api # type: ignore


_RUBRIQUES = [
    ('1', "1 Traitements, salaires"),
    ('2', "2 Revenus de capitaux mobiliers"),
    ('3', "3 Plus-values et gains divers"),
    ('4', "4 Revenus fonciers"),
    ('5', "5 Revenus des professions non salariées"),
    ('6', "6 Charges déductibles"),
    ('7', "7 Réductions et crédits d'impôt"),
    ('8', "8 Divers"),
]

_DECLARANTS = [
    ('1'    , "Déclarant 1"),
    ('2'    , "Déclarant 2"),
    ('foyer', "Foyer"),
]

_ROLES_CASE = [
    ('salaire'    , "Salaire"),
    ('frais_reels', "Frais réels"),
    ('dividende'  , "Dividendes"),
    ('capitaux'   , "Revenu de capitaux"),
    ('taux_forfaitaire', "Revenu au taux forfaitaire"),
    ('foncier'    , "Revenu foncier (2044)"),
    ('deficit_foncier', "Déficit foncier imputable (2044)"),
    ('revenu_net' , "Revenu net"),
    ('taux_effectif', "Revenu exonéré (taux effectif)"),
    ('micro'      , "Revenu micro (abattement)"),
    ('per'        , "Versement PER"),
    ('charge'     , "Charge déductible"),
    ('reduction'  , "Réduction"),
    ('don_75'     , "Don à 75 %"),
    ('don_66'     , "Don à 66 %"),
    ('credit'     , "Crédit d'impôt"),
    ('information', "Information"),
]

_ROLES_2044 = [
    ('recette'          , "Recette (211 à 214)"),
    ('frais'            , "Frais et charges (221 à 229)"),
    ('regularisation'   , "Régularisation (230, déduite des frais)"),
    ('interets'         , "Intérêts d'emprunt (250)"),
    ('deficit_anterieur', "Déficits antérieurs (450)"),
    ('information'      , "Information"),
]

_ETATS_DOCUMENT = [
    ('a_faire', "À faire"),
    ('recu'   , "Reçu"),
    ('fait'   , "Fait"),
    ('ras'    , "RAS"),
]


class IsImpotDeclaration(models.Model):
    """Fiche de l'impôt sur le revenu d'une année de revenus : check-list des
    documents, cases de la déclaration, 2044, PER, barème et calcul de l'impôt."""
    _name = 'is.impot.declaration'
    _inherit = ['mail.thread']
    _description = "Déclaration d'impôt sur le revenu"
    _order = 'annee desc, id desc'

    name  = fields.Char("Déclaration", compute='_compute_name', store=True)
    annee = fields.Integer("Année des revenus", required=True, default=lambda self: fields.Date.today().year)
    state = fields.Selection([
        ('brouillon', "Brouillon"),
        ('declaree' , "Déclarée"),
        ('avis'     , "Avis reçu"),
    ], "État", default='brouillon', required=True, tracking=True)
    nb_parts      = fields.Float("Nombre de parts", digits=(4, 2), default=2)
    nb_parts_base = fields.Float("Parts de base", digits=(4, 2), default=2, help="Parts sans les demi-parts supplémentaires (2 pour un couple), pour le plafonnement du quotient familial")
    commentaire   = fields.Text("Commentaire")

    # Barème et paramètres de l'année
    tranche_ids          = fields.One2many('is.impot.tranche', 'declaration_id', "Tranches", copy=False)
    plafond_demi_part    = fields.Float("Plafond par demi-part", digits=(12, 0), help="Plafond de l'avantage du quotient familial par demi-part supplémentaire")
    decote_forfait       = fields.Float("Décote : forfait", digits=(12, 0), help="Forfait pour une imposition commune")
    decote_taux          = fields.Float("Décote : taux (%)", digits=(5, 2), default=45.25)
    abattement_taux      = fields.Float("Abattement salaires (%)", digits=(5, 2), default=10)
    abattement_min       = fields.Float("Abattement : minimum", digits=(12, 0))
    abattement_max       = fields.Float("Abattement : maximum", digits=(12, 0))
    dividende_abattement = fields.Float("Abattement dividendes (%)", digits=(5, 2), default=40)
    plafond_niches       = fields.Float("Plafond des niches", digits=(12, 0), default=10000)
    don_75_plafond       = fields.Float("Dons à 75 % : plafond", digits=(12, 0), default=1000, help="Au-delà, l'excédent passe à 66 %")
    don_75_taux          = fields.Float("Dons à 75 % : taux (%)", digits=(5, 2), default=75)
    don_66_taux          = fields.Float("Dons à 66 % : taux (%)", digits=(5, 2), default=66)
    don_66_limite        = fields.Float("Dons à 66 % : limite (% du revenu imposable)", digits=(5, 2), default=20)
    pass_montant         = fields.Float("PASS", digits=(12, 0), help="Plafond annuel de la Sécurité sociale (plancher et plafond du PER)")
    plafond_deficit_foncier = fields.Float("Déficit foncier : plafond imputable", digits=(12, 0), default=10700, help="Part du déficit (hors intérêts d'emprunt) imputable sur le revenu global")

    # PER
    plafond_per_1 = fields.Float("Plafond PER déclarant 1", digits=(12, 0), help="Avis d'impôt, cadre « Plafond épargne retraite »")
    plafond_per_2 = fields.Float("Plafond PER déclarant 2", digits=(12, 0), help="Avis d'impôt, cadre « Plafond épargne retraite »")
    per_6qr       = fields.Boolean("Mise en commun des plafonds (6QR)")

    # Lignes
    document_ids    = fields.One2many('is.impot.document'   , 'declaration_id', "Documents"  , copy=False)
    case_ids        = fields.One2many('is.impot.case'       , 'declaration_id', "Cases"      , copy=False)
    bien_ids        = fields.One2many('is.impot.bien'       , 'declaration_id', "Biens"      , copy=False)
    ligne_2044_ids  = fields.One2many('is.impot.ligne.2044' , 'declaration_id', "Lignes 2044", copy=False)

    # 2044
    resultat_2044    = fields.Float("Résultat 2044 (420)"     , digits=(12, 0), compute='_compute_resultat_2044', store=True)
    deficit_2044     = fields.Float("Déficits antérieurs (450)", digits=(12, 0), compute='_compute_resultat_2044', store=True)
    resultat_foncier = fields.Float("Revenu foncier imposable", digits=(12, 0), compute='_compute_resultat_2044', store=True, help="Résultat 420 moins les déficits antérieurs, reporté en 4BA")
    deficit_imputable  = fields.Float("Déficit imputable sur le revenu global (4BC)", digits=(12, 0), compute='_compute_resultat_2044', store=True, help="Déficit hors intérêts d'emprunt, dans la limite du plafond")
    deficit_reportable = fields.Float("Déficit reportable sur les revenus fonciers (4BB)", digits=(12, 0), compute='_compute_resultat_2044', store=True, help="Part due aux intérêts d'emprunt et part au-delà du plafond")

    # Calcul
    salaires_net         = fields.Float("Salaires après abattement", digits=(12, 0), compute='_compute_calcul', store=True)
    revenus_capitaux     = fields.Float("Revenus de capitaux"      , digits=(12, 0), compute='_compute_calcul', store=True)
    revenus_fonciers     = fields.Float("Revenus fonciers"         , digits=(12, 0), compute='_compute_calcul', store=True)
    revenus_nets         = fields.Float("Autres revenus nets"      , digits=(12, 0), compute='_compute_calcul', store=True)
    revenu_brut_global   = fields.Float("Revenu brut global"       , digits=(12, 0), compute='_compute_calcul', store=True)
    charges_deductibles  = fields.Float("Charges déductibles"      , digits=(12, 0), compute='_compute_calcul', store=True)
    versement_per_1      = fields.Float("Versements PER déclarant 1", digits=(12, 0), compute='_compute_calcul', store=True)
    versement_per_2      = fields.Float("Versements PER déclarant 2", digits=(12, 0), compute='_compute_calcul', store=True)
    deduction_per_1      = fields.Float("Déduction PER déclarant 1" , digits=(12, 0), compute='_compute_calcul', store=True)
    deduction_per_2      = fields.Float("Déduction PER déclarant 2" , digits=(12, 0), compute='_compute_calcul', store=True)
    deduction_per        = fields.Float("Déduction PER"             , digits=(12, 0), compute='_compute_calcul', store=True)
    reste_per_1          = fields.Float("Reste déductible déclarant 1", digits=(12, 0), compute='_compute_calcul', store=True)
    reste_per_2          = fields.Float("Reste déductible déclarant 2", digits=(12, 0), compute='_compute_calcul', store=True)
    reste_per_foyer      = fields.Float("Reste déductible foyer (6QR)", digits=(12, 0), compute='_compute_calcul', store=True)
    economie_per         = fields.Float("Économie d'impôt du PER"   , digits=(12, 0), compute='_compute_calcul', store=True, help="Déduction PER × taux marginal")
    revenu_imposable     = fields.Float("Revenu imposable"          , digits=(12, 0), compute='_compute_calcul', store=True)
    quotient_familial    = fields.Float("Quotient familial"         , digits=(12, 0), compute='_compute_calcul', store=True)
    impot_bareme         = fields.Float("Impôt du barème"           , digits=(12, 0), compute='_compute_calcul', store=True)
    plafonnement_qf      = fields.Float("Plafonnement du quotient familial", digits=(12, 0), compute='_compute_calcul', store=True)
    impot_brut           = fields.Float("Impôt brut"                , digits=(12, 0), compute='_compute_calcul', store=True)
    decote               = fields.Float("Décote"                    , digits=(12, 0), compute='_compute_calcul', store=True)
    reduction_niches     = fields.Float("Réductions plafonnées (niches)", digits=(12, 0), compute='_compute_calcul', store=True)
    reduction_autres     = fields.Float("Autres réductions"         , digits=(12, 0), compute='_compute_calcul', store=True)
    reduction_dons       = fields.Float("Réductions pour dons"      , digits=(12, 0), compute='_compute_calcul', store=True)
    reductions_imputees  = fields.Float("Réductions imputées"       , digits=(12, 0), compute='_compute_calcul', store=True, help="Réductions limitées à l'impôt après décote")
    impot_forfaitaire    = fields.Float("Impôt au taux forfaitaire" , digits=(12, 0), compute='_compute_calcul', store=True, help="Revenus au taux forfaitaire (12,8 %...), ajoutés après les réductions")
    credits              = fields.Float("Crédits d'impôt"          , digits=(12, 0), compute='_compute_calcul', store=True)
    impot_net            = fields.Float("Impôt net"                 , digits=(12, 0), compute='_compute_calcul', store=True)
    taux_marginal        = fields.Float("Taux marginal (%)"         , digits=(5, 2) , compute='_compute_calcul', store=True)
    taux_moyen           = fields.Float("Taux moyen (%)"            , digits=(5, 2) , compute='_compute_calcul', store=True, help="Impôt net / revenu imposable")

    # Avis
    impot_avis = fields.Float("Impôt de l'avis", digits=(12, 0), tracking=True)
    ecart_avis = fields.Float("Écart avec l'avis", digits=(12, 0), compute='_compute_ecart_avis', store=True)

    # Contrôles
    nb_documents_a_faire = fields.Integer("Documents à faire", compute='_compute_controles')
    nb_cases_a_saisir    = fields.Integer("Cases à saisir"   , compute='_compute_controles')
    nb_alertes           = fields.Integer("Alertes"          , compute='_compute_controles')
    nb_documents         = fields.Integer("Documents"        , compute='_compute_nb_lignes')
    nb_cases             = fields.Integer("Cases"            , compute='_compute_nb_lignes')
    nb_details           = fields.Integer("Détails"          , compute='_compute_nb_lignes')
    nb_lignes_2044       = fields.Integer("Lignes 2044"      , compute='_compute_nb_lignes')


    @api.depends('annee')
    def _compute_name(self):
        for obj in self:
            obj.name = "Impôt %s (revenus %s)" % (obj.annee + 1, obj.annee) if obj.annee else False


    @api.depends('ligne_2044_ids.montant', 'ligne_2044_ids.role', 'plafond_deficit_foncier')
    def _compute_resultat_2044(self):
        for obj in self:
            def total(role):
                return sum(obj.ligne_2044_ids.filtered(lambda l: l.role == role).mapped('montant'))
            recettes = total('recette')
            frais    = total('frais') - total('regularisation')
            interets = total('interets')
            resultat = recettes - frais - interets
            deficit  = total('deficit_anterieur')
            # Déficit : la part due aux intérêts d'emprunt ne s'impute que sur les revenus fonciers futurs
            imputable = reportable = 0
            if resultat < 0:
                if interets > recettes:
                    deficit_interets = interets - recettes
                    deficit_autres   = frais
                else:
                    deficit_interets = 0
                    deficit_autres   = -resultat
                imputable  = min(deficit_autres, obj.plafond_deficit_foncier) if obj.plafond_deficit_foncier else deficit_autres
                imputable  = max(0, imputable)
                reportable = deficit_interets + deficit_autres - imputable
            obj.resultat_2044      = resultat
            obj.deficit_2044       = deficit
            obj.resultat_foncier   = max(0, resultat - deficit)
            obj.deficit_imputable  = imputable
            obj.deficit_reportable = reportable


    def _impot_bareme(self, revenu, parts):
        self.ensure_one()
        if parts <= 0 or revenu <= 0:
            return 0
        quotient = revenu / parts
        impot = 0
        for tranche in self.tranche_ids:
            haute = tranche.limite_haute or float('inf')
            impot += max(0, min(quotient, haute) - tranche.limite_basse) * tranche.taux / 100
        return impot * parts


    @api.depends(
        'nb_parts', 'nb_parts_base', 'plafond_demi_part', 'decote_forfait', 'decote_taux',
        'abattement_taux', 'abattement_min', 'abattement_max', 'dividende_abattement',
        'plafond_niches', 'don_75_plafond', 'don_75_taux', 'don_66_taux', 'don_66_limite',
        'plafond_per_1', 'plafond_per_2', 'per_6qr',
        'tranche_ids.limite_basse', 'tranche_ids.limite_haute', 'tranche_ids.taux',
        'case_ids.montant', 'case_ids.role', 'case_ids.declarant', 'case_ids.reduction',
        'case_ids.plafond', 'case_ids.plafond_niches', 'case_ids.taux',
        'resultat_foncier',
    )
    def _compute_calcul(self):
        for obj in self:
            cases = obj.case_ids

            def total(role, declarant=None):
                lignes = cases.filtered(lambda c: c.role == role and (declarant is None or c.declarant == declarant))
                return sum(lignes.mapped('montant'))

            # Salaires : abattement de 10 % (minimum, maximum) ou frais réels, par déclarant
            salaires_net = 0
            for declarant, _libelle in _DECLARANTS:
                salaires = total('salaire', declarant)
                frais    = total('frais_reels', declarant)
                if not salaires:
                    continue
                if frais:
                    abattement = frais
                else:
                    abattement = salaires * obj.abattement_taux / 100
                    abattement = max(abattement, obj.abattement_min)
                    if obj.abattement_max:
                        abattement = min(abattement, obj.abattement_max)
                salaires_net += max(0, salaires - min(abattement, salaires))

            revenus_capitaux = total('dividende') * (1 - obj.dividende_abattement / 100) + total('capitaux')
            revenus_fonciers = total('foncier') - total('deficit_foncier')
            revenus_nets     = total('revenu_net') + sum(c.montant * (1 - c.taux / 100) for c in cases if c.role == 'micro')
            impot_forfaitaire = sum(c.montant * c.taux / 100 for c in cases if c.role == 'taux_forfaitaire')
            revenu_brut      = salaires_net + revenus_capitaux + revenus_fonciers + revenus_nets

            # Charges déductibles, limitées à leur plafond
            charges = 0
            for case in cases.filtered(lambda c: c.role == 'charge'):
                charges += min(case.montant, case.plafond) if case.plafond else case.montant

            # PER : limité au plafond de chaque déclarant, mise en commun avec la 6QR
            versement_1 = total('per', '1') + total('per', 'foyer')
            versement_2 = total('per', '2')
            deduction_1 = min(versement_1, obj.plafond_per_1)
            deduction_2 = min(versement_2, obj.plafond_per_2)
            if obj.per_6qr:
                dispo_1 = obj.plafond_per_1 - deduction_1
                dispo_2 = obj.plafond_per_2 - deduction_2
                transfert_1 = min(versement_1 - deduction_1, dispo_2)
                transfert_2 = min(versement_2 - deduction_2, dispo_1)
                deduction_1 += transfert_1
                deduction_2 += transfert_2
            deduction_per = deduction_1 + deduction_2

            revenu_imposable = max(0, revenu_brut - charges - deduction_per)
            quotient = revenu_imposable / obj.nb_parts if obj.nb_parts else 0

            # Taux effectif : barème appliqué au revenu imposable + revenus exonérés, au prorata
            exoneres = total('taux_effectif')
            def bareme(parts):
                if exoneres and revenu_imposable:
                    total_revenus = revenu_imposable + exoneres
                    return obj._impot_bareme(total_revenus, parts) * revenu_imposable / total_revenus
                return obj._impot_bareme(revenu_imposable, parts)

            # Barème avec plafonnement du quotient familial
            impot_parts = bareme(obj.nb_parts)
            impot_brut  = impot_parts
            plafonnement_qf = 0
            if obj.nb_parts_base and obj.nb_parts > obj.nb_parts_base and obj.plafond_demi_part:
                impot_base = bareme(obj.nb_parts_base)
                avantage_max = (obj.nb_parts - obj.nb_parts_base) * 2 * obj.plafond_demi_part
                if impot_base - impot_parts > avantage_max:
                    impot_brut = impot_base - avantage_max
                    plafonnement_qf = impot_brut - impot_parts

            # Décote
            decote = 0
            if obj.decote_forfait and obj.decote_taux and impot_brut < obj.decote_forfait / (obj.decote_taux / 100):
                decote = min(impot_brut, max(0, obj.decote_forfait - impot_brut * obj.decote_taux / 100))
            impot_apres_decote = impot_brut - decote

            # Réductions et crédits soumis au plafond des niches : l'excédent est retiré des réductions d'abord
            reductions = cases.filtered(lambda c: c.role == 'reduction')
            credits_cases = cases.filtered(lambda c: c.role == 'credit')
            reduction_niches = sum(reductions.filtered('plafond_niches').mapped('reduction'))
            credits_niches   = sum(credits_cases.filtered('plafond_niches').mapped('reduction'))
            plafond_niches   = obj.plafond_niches or float('inf')
            if reduction_niches + credits_niches > plafond_niches:
                credits_niches   = min(credits_niches, plafond_niches)
                reduction_niches = plafond_niches - credits_niches
            reduction_autres = sum(reductions.filtered(lambda c: not c.plafond_niches).mapped('reduction'))
            # Dons à 75 % : plafond de la case s'il est saisi, sinon plafond commun de la fiche
            dons_75 = total('don_75')
            cases_75 = cases.filtered(lambda c: c.role == 'don_75')
            base_75 = sum(min(c.montant, c.plafond) for c in cases_75 if c.plafond)
            sans_plafond = sum(c.montant for c in cases_75 if not c.plafond)
            base_75 += min(sans_plafond, obj.don_75_plafond) if obj.don_75_plafond else sans_plafond
            base_66 = total('don_66') + dons_75 - base_75
            base_66 = min(base_66, revenu_imposable * obj.don_66_limite / 100)
            reduction_dons = base_75 * obj.don_75_taux / 100 + base_66 * obj.don_66_taux / 100
            reductions_imputees = min(impot_apres_decote, reduction_niches + reduction_autres + reduction_dons)

            credits = sum(credits_cases.filtered(lambda c: not c.plafond_niches).mapped('reduction')) + credits_niches

            taux_marginal = 0
            for tranche in obj.tranche_ids:
                if quotient > tranche.limite_basse:
                    taux_marginal = max(taux_marginal, tranche.taux)

            impot_net = round(impot_apres_decote - reductions_imputees + impot_forfaitaire - credits)

            obj.salaires_net        = salaires_net
            obj.revenus_capitaux    = revenus_capitaux
            obj.revenus_fonciers    = revenus_fonciers
            obj.revenus_nets        = revenus_nets
            obj.revenu_brut_global  = revenu_brut
            obj.charges_deductibles = charges
            obj.versement_per_1     = versement_1
            obj.versement_per_2     = versement_2
            obj.deduction_per_1     = deduction_1
            obj.deduction_per_2     = deduction_2
            obj.deduction_per       = deduction_per
            obj.reste_per_1         = max(0, obj.plafond_per_1 - versement_1)
            obj.reste_per_2         = max(0, obj.plafond_per_2 - versement_2)
            obj.reste_per_foyer     = max(0, obj.plafond_per_1 + obj.plafond_per_2 - versement_1 - versement_2)
            obj.economie_per        = deduction_per * taux_marginal / 100
            obj.revenu_imposable    = revenu_imposable
            obj.quotient_familial   = quotient
            obj.impot_bareme        = impot_parts
            obj.plafonnement_qf     = plafonnement_qf
            obj.impot_brut          = impot_brut
            obj.decote              = decote
            obj.reduction_niches    = reduction_niches
            obj.reduction_autres    = reduction_autres
            obj.reduction_dons      = reduction_dons
            obj.reductions_imputees = reductions_imputees
            obj.impot_forfaitaire   = impot_forfaitaire
            obj.credits             = credits
            obj.impot_net           = impot_net
            obj.taux_marginal       = taux_marginal
            obj.taux_moyen          = impot_net / revenu_imposable * 100 if revenu_imposable else 0


    @api.depends('impot_avis', 'impot_net')
    def _compute_ecart_avis(self):
        for obj in self:
            obj.ecart_avis = obj.impot_avis - obj.impot_net if obj.impot_avis else 0


    @api.depends('document_ids.state', 'document_ids.alerte', 'case_ids.saisi', 'case_ids.montant', 'case_ids.alerte')
    def _compute_controles(self):
        for obj in self:
            obj.nb_documents_a_faire = len(obj.document_ids.filtered(lambda d: d.state in ('a_faire', 'recu')))
            obj.nb_cases_a_saisir    = len(obj.case_ids.filtered(lambda c: not c.saisi and c.montant))
            obj.nb_alertes           = len(obj.document_ids.filtered('alerte')) + len(obj.case_ids.filtered('alerte'))

    def _compute_nb_lignes(self):
        Detail = self.env['is.impot.case.detail']
        for obj in self:
            obj.nb_documents   = len(obj.document_ids)
            obj.nb_cases       = len(obj.case_ids)
            obj.nb_details     = Detail.search_count([('declaration_id', '=', obj.id)])
            obj.nb_lignes_2044 = len(obj.ligne_2044_ids)

    def _action_lignes(self, model, titre, view_mode='list', context=None):
        """Lignes d'un tableau de la fiche dans une vue liste, pour filtrer et regrouper."""
        self.ensure_one()
        return {
            'type'     : 'ir.actions.act_window',
            'name'     : "%s : %s" % (titre, self.name),
            'res_model': model,
            'view_mode': view_mode,
            'domain'   : [('declaration_id', '=', self.id)],
            'context'  : dict(context or {}, default_declaration_id=self.id),
            'target'   : 'current',
        }

    def action_voir_documents(self):
        return self._action_lignes('is.impot.document', "Documents")

    def action_voir_cases(self):
        return self._action_lignes('is.impot.case', "Cases", 'list,form', {'search_default_group_rubrique': 1})

    def action_voir_details(self):
        return self._action_lignes('is.impot.case.detail', "Détails des cases", context={'search_default_group_case': 1})

    def action_voir_lignes_2044(self):
        return self._action_lignes('is.impot.ligne.2044', "Lignes 2044", context={'search_default_group_bien': 1})


    def action_dupliquer_annee_suivante(self):
        """Fiche de l'année suivante : lignes recopiées, montant N en N-1,
        montants, coches, états et dates remis à zéro.
        'name' passé à chaque copy() : sinon Odoo ajoute « (copie) » au libellé."""
        self.ensure_one()
        new = self.copy({'annee': self.annee + 1, 'state': 'brouillon', 'impot_avis': 0})
        for tranche in self.tranche_ids:
            tranche.copy({'declaration_id': new.id})
        biens = {}
        for bien in self.bien_ids:
            biens[bien.id] = bien.copy({'declaration_id': new.id, 'name': bien.name})
        documents = {}
        for document in self.document_ids:
            documents[document.id] = document.copy({
                'declaration_id': new.id,
                'name'          : document.name,
                'state'         : 'a_faire',
                'date'          : False,
            })
        for ligne in self.ligne_2044_ids:
            ligne.copy({
                'declaration_id': new.id,
                'name'          : ligne.name,
                'bien_id'       : biens[ligne.bien_id.id].id if ligne.bien_id else False,
                'montant'       : 0,
                'montant_n1'    : ligne.montant,
                'document_ids'  : [(6, 0, [documents[d.id].id for d in ligne.document_ids])],
            })
        for case in self.case_ids:
            new_case = case.copy({
                'declaration_id': new.id,
                'name'          : case.name,
                'montant'       : 0,
                'montant_n1'    : case.montant,
                'saisi'         : False,
                'document_ids'  : [(6, 0, [documents[d.id].id for d in case.document_ids])],
            })
            for detail in case.detail_ids:
                detail.copy({
                    'case_id'    : new_case.id,
                    'name'       : detail.name,
                    'montant'    : 0,
                    'montant_n1' : detail.montant,
                    'document_id': documents[detail.document_id.id].id if detail.document_id else False,
                })
        return {
            'type'     : 'ir.actions.act_window',
            'res_model': self._name,
            'res_id'   : new.id,
            'view_mode': 'form',
            'target'   : 'current',
        }


class IsImpotTranche(models.Model):
    _name = 'is.impot.tranche'
    _description = "Tranche du barème de l'impôt"
    _order = 'declaration_id, limite_basse'

    declaration_id = fields.Many2one('is.impot.declaration', "Déclaration", required=True, ondelete='cascade', index=True)
    limite_basse   = fields.Float("Limite basse", digits=(12, 0), help="Limite haute de la tranche précédente")
    limite_haute   = fields.Float("Limite haute", digits=(12, 0), help="0 : sans limite")
    taux           = fields.Float("Taux (%)", digits=(5, 2))
    montant        = fields.Float("Montant dans la tranche", digits=(12, 0), compute='_compute_montant', help="Pour une part")
    impot          = fields.Float("Impôt de la tranche"    , digits=(12, 0), compute='_compute_montant', help="Pour toutes les parts")

    @api.depends('limite_basse', 'limite_haute', 'taux', 'declaration_id.quotient_familial', 'declaration_id.nb_parts')
    def _compute_montant(self):
        for obj in self:
            quotient = obj.declaration_id.quotient_familial
            haute = obj.limite_haute or float('inf')
            obj.montant = max(0, min(quotient, haute) - obj.limite_basse)
            obj.impot   = obj.montant * obj.taux / 100 * obj.declaration_id.nb_parts


class IsImpotDocument(models.Model):
    """Check-list des documents à récupérer pour la déclaration."""
    _name = 'is.impot.document'
    _description = "Document de la déclaration d'impôt"
    _order = 'declaration_id, sequence, id'

    declaration_id = fields.Many2one('is.impot.declaration', "Déclaration", required=True, ondelete='cascade', index=True)
    sequence       = fields.Integer("N°", default=10)
    name           = fields.Char("Document", required=True)
    organisme      = fields.Char("Organisme")
    state          = fields.Selection(_ETATS_DOCUMENT, "État", default='a_faire', required=True)
    date           = fields.Date("Date", help="Date de réception ou de traitement")
    url            = fields.Char("Espace client")
    identifiant    = fields.Char("Identifiant", help="N° d'associé, de contrat, SIRET... Jamais de mot de passe")
    commentaire    = fields.Text("Commentaire")
    attachment_ids = fields.Many2many('ir.attachment', 'is_impot_document_attachment_rel', 'document_id', 'attachment_id', "Pièces jointes", copy=False)
    case_ids       = fields.Many2many('is.impot.case', 'is_impot_document_case_rel', 'document_id', 'case_id', "Cases", copy=False)
    ligne_2044_ids = fields.Many2many('is.impot.ligne.2044', 'is_impot_document_ligne_2044_rel', 'document_id', 'ligne_id', "Lignes 2044", copy=False)
    detail_ids     = fields.One2many('is.impot.case.detail', 'document_id', "Détails des cases")
    alerte         = fields.Char("Alerte", compute='_compute_alerte')

    @api.depends('state', 'case_ids.montant', 'ligne_2044_ids.montant')
    def _compute_alerte(self):
        for obj in self:
            alerte = False
            lignes = obj.case_ids.mapped('montant') + obj.ligne_2044_ids.mapped('montant')
            if obj.state == 'fait' and lignes and not any(lignes):
                alerte = "Document fait, cases vides"
            obj.alerte = alerte


class IsImpotCase(models.Model):
    """Case de la déclaration. Le calcul utilise le rôle, jamais le n° de case."""
    _name = 'is.impot.case'
    _description = "Case de la déclaration d'impôt"
    _order = 'declaration_id, rubrique, sequence, id'

    declaration_id = fields.Many2one('is.impot.declaration', "Déclaration", required=True, ondelete='cascade', index=True)
    sequence       = fields.Integer("Ordre", default=10)
    rubrique       = fields.Selection(_RUBRIQUES, "Rubrique", required=True, default='1')
    case           = fields.Char("Case", help="N° de la case de la déclaration (1AJ, 6NS, 7UF...)")
    name           = fields.Char("Libellé", required=True)
    declarant      = fields.Selection(_DECLARANTS, "Déclarant", required=True, default='foyer')
    role           = fields.Selection(_ROLES_CASE, "Rôle", required=True, default='information', help="Seul champ utilisé par le calcul")
    origine        = fields.Selection([
        ('prerempli', "Pré-remplie"),
        ('a_saisir' , "À saisir"),
    ], "Origine", default='a_saisir')
    montant        = fields.Float("Montant", digits=(12, 0), compute='_compute_montant', store=True, readonly=False, help="Somme du détail s'il y en a un ; 2044 pour les rôles « Revenu foncier » et « Déficit foncier imputable »")
    montant_n1     = fields.Float("N-1", digits=(12, 0))
    taux           = fields.Float("Taux (%)", digits=(5, 2), help="Réduction, taux forfaitaire : taux appliqué au montant. Revenu micro : taux d'abattement. Crédit d'impôt : taux appliqué au montant (vide : montant entier)")
    plafond        = fields.Float("Plafond", digits=(12, 0), help="Montant retenu au plus (charge déductible, réduction, don à 75 % : vide = plafond de la fiche)")
    plafond_niches = fields.Boolean("Niches", help="Réduction ou crédit d'impôt soumis au plafond global des niches fiscales")
    reduction      = fields.Float("Réduction / crédit", digits=(12, 0), compute='_compute_reduction', store=True)
    saisi          = fields.Boolean("Saisi", help="Saisi dans la déclaration en ligne")
    commentaire    = fields.Char("Commentaire")
    detail_ids     = fields.One2many('is.impot.case.detail', 'case_id', "Détail", copy=False)
    nb_detail      = fields.Integer("Nb détails", compute='_compute_nb_detail')
    document_ids   = fields.Many2many('is.impot.document', 'is_impot_document_case_rel', 'case_id', 'document_id', "Documents", copy=False)
    alerte         = fields.Char("Alerte", compute='_compute_alerte')

    @api.depends('case', 'name')
    def _compute_display_name(self):
        for obj in self:
            obj.display_name = "%s %s" % (obj.case, obj.name) if obj.case else obj.name

    @api.depends('detail_ids')
    def _compute_nb_detail(self):
        for obj in self:
            obj.nb_detail = len(obj.detail_ids)

    @api.depends('detail_ids.montant', 'role', 'declaration_id.resultat_foncier', 'declaration_id.deficit_imputable')
    def _compute_montant(self):
        for obj in self:
            if obj.role == 'foncier':
                obj.montant = obj.declaration_id.resultat_foncier
            elif obj.role == 'deficit_foncier':
                obj.montant = obj.declaration_id.deficit_imputable
            elif obj.detail_ids:
                obj.montant = sum(obj.detail_ids.mapped('montant'))
            else:
                obj.montant = obj.montant

    @api.depends('montant', 'taux', 'plafond', 'role', 'detail_ids.reduction',
                 'declaration_id.don_75_plafond', 'declaration_id.don_75_taux', 'declaration_id.don_66_taux')
    def _compute_reduction(self):
        for obj in self:
            declaration = obj.declaration_id
            reduction = 0
            if obj.role == 'reduction':
                if obj.detail_ids:
                    reduction = sum(obj.detail_ids.mapped('reduction'))
                    if obj.plafond and obj.montant > obj.plafond:
                        reduction = reduction * obj.plafond / obj.montant
                else:
                    base = min(obj.montant, obj.plafond) if obj.plafond else obj.montant
                    reduction = base * obj.taux / 100
            elif obj.role == 'don_75':
                plafond = obj.plafond or declaration.don_75_plafond
                base_75 = min(obj.montant, plafond) if plafond else obj.montant
                reduction = base_75 * declaration.don_75_taux / 100 + (obj.montant - base_75) * declaration.don_66_taux / 100
            elif obj.role == 'don_66':
                reduction = obj.montant * declaration.don_66_taux / 100
            elif obj.role == 'credit':
                reduction = obj.montant * obj.taux / 100 if obj.taux else obj.montant
            obj.reduction = reduction

    @api.depends('montant', 'document_ids.state')
    def _compute_alerte(self):
        for obj in self:
            alerte = False
            if obj.montant and obj.document_ids and not obj.document_ids.filtered(lambda d: d.state == 'fait'):
                alerte = "Aucun document fait"
            obj.alerte = alerte

    def action_ouvrir_case(self):
        self.ensure_one()
        return {
            'type'     : 'ir.actions.act_window',
            'name'     : self.display_name,
            'res_model': self._name,
            'res_id'   : self.id,
            'view_mode': 'form',
            'target'   : 'new',
        }


class IsImpotCaseDetail(models.Model):
    """Détail d'une case : un don, une souscription, un investissement..."""
    _name = 'is.impot.case.detail'
    _description = "Détail d'une case de la déclaration d'impôt"
    _order = 'case_id, sequence, id'

    case_id        = fields.Many2one('is.impot.case', "Case", required=True, ondelete='cascade', index=True)
    declaration_id = fields.Many2one(related='case_id.declaration_id', store=True)
    sequence       = fields.Integer("Ordre", default=10)
    name           = fields.Char("Libellé", required=True)
    document_id    = fields.Many2one('is.impot.document', "Document", ondelete='set null')
    montant        = fields.Float("Montant", digits=(12, 0), help="Versé ou investi")
    montant_n1     = fields.Float("N-1", digits=(12, 0))
    taux           = fields.Float("Taux (%)", digits=(5, 2), help="Vide : taux de la case")
    reduction      = fields.Float("Réduction", digits=(12, 0), compute='_compute_reduction', store=True)

    @api.depends('montant', 'taux', 'case_id.taux')
    def _compute_reduction(self):
        for obj in self:
            obj.reduction = obj.montant * (obj.taux or obj.case_id.taux) / 100


class IsImpotBien(models.Model):
    """Bien loué, pour la 2044."""
    _name = 'is.impot.bien'
    _description = "Bien loué (2044)"
    _order = 'declaration_id, sequence, id'

    declaration_id = fields.Many2one('is.impot.declaration', "Déclaration", required=True, ondelete='cascade', index=True)
    sequence       = fields.Integer("Ordre", default=10)
    name           = fields.Char("Bien", required=True)
    adresse        = fields.Char("Adresse")
    ligne_2044_ids = fields.One2many('is.impot.ligne.2044', 'bien_id', "Lignes 2044")
    recettes       = fields.Float("Recettes (215)"      , digits=(12, 0), compute='_compute_totaux', store=True)
    frais          = fields.Float("Frais (240)"         , digits=(12, 0), compute='_compute_totaux', store=True)
    interets       = fields.Float("Intérêts (250)"      , digits=(12, 0), compute='_compute_totaux', store=True)
    resultat       = fields.Float("Résultat (261, 263)" , digits=(12, 0), compute='_compute_totaux', store=True)

    @api.depends('ligne_2044_ids.montant', 'ligne_2044_ids.role')
    def _compute_totaux(self):
        for obj in self:
            def total(role):
                return sum(obj.ligne_2044_ids.filtered(lambda l: l.role == role).mapped('montant'))
            obj.recettes = total('recette')
            obj.frais    = total('frais') - total('regularisation')
            obj.interets = total('interets')
            obj.resultat = obj.recettes - obj.frais - obj.interets


class IsImpotLigne2044(models.Model):
    """Ligne de la 2044 pour un bien."""
    _name = 'is.impot.ligne.2044'
    _description = "Ligne de la 2044"
    _order = 'declaration_id, bien_id, sequence, ligne, id'

    declaration_id = fields.Many2one('is.impot.declaration', "Déclaration", required=True, ondelete='cascade', index=True)
    bien_id        = fields.Many2one('is.impot.bien', "Bien", ondelete='cascade', domain="[('declaration_id', '=', declaration_id)]")
    sequence       = fields.Integer("Ordre", default=10)
    ligne          = fields.Char("Ligne", help="N° de ligne de la 2044 (211, 221, 250...)")
    name           = fields.Char("Libellé", required=True)
    role           = fields.Selection(_ROLES_2044, "Rôle", required=True, default='frais')
    montant        = fields.Float("Montant", digits=(12, 0))
    montant_n1     = fields.Float("N-1", digits=(12, 0))
    commentaire    = fields.Char("Commentaire")
    document_ids   = fields.Many2many('is.impot.document', 'is_impot_document_ligne_2044_rel', 'ligne_id', 'document_id', "Documents", copy=False)

    @api.depends('ligne', 'name', 'bien_id')
    def _compute_display_name(self):
        for obj in self:
            obj.display_name = " ".join(x for x in (obj.ligne, obj.name, obj.bien_id.name and "(%s)" % obj.bien_id.name) if x)
