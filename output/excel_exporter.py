from datetime import datetime, date
from pathlib import Path
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database import AsyncSessionLocal
from leadgen.core.database.models import Lead, Company, Person, Contact, LeadStatus

log = get_logger(__name__)


class ExcelExporter:
    """Export leads to Excel files."""
    
    HEADERS = [
        'Источник',
        'Ссылка',
        'Название компании',
        'ИНН',
        'ОГРН',
        'Выручка (млн руб)',
        'Сотрудников',
        'ФИО ЛПР',
        'Должность',
        'Мобильные телефоны',
        'Адрес',
        'Статус',
        'Дата добавления',
    ]
    
    def __init__(self, output_dir: str = None):
        self.output_dir = Path(output_dir) if output_dir else settings.base_dir / 'exports'
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def export_daily(self, target_date: date = None) -> str:
        """
        Export leads for a specific date to Excel.
        
        Returns:
            Path to generated file
        """
        if target_date is None:
            target_date = date.today()
        
        log.info('Exporting daily report', date=target_date.isoformat())
        
        async with AsyncSessionLocal() as db:
            # Get leads with contacts
            result = await db.execute(
                select(Lead)
                .where(
                    Lead.status.in_([LeadStatus.CONTACT_FOUND, LeadStatus.ENRICHED]),
                    Lead.created_at >= datetime.combine(target_date, datetime.min.time()),
                    Lead.created_at < datetime.combine(target_date, datetime.max.time()),
                )
                .options(
                    selectinload(Lead.company).selectinload(Company.persons).selectinload(Person.contacts)
                )
                .order_by(Lead.created_at.desc())
            )
            leads = result.scalars().all()
        
        # Generate Excel
        filepath = self._generate_excel(leads, target_date)
        
        log.info('Daily export completed', filepath=str(filepath), leads_count=len(leads))
        return str(filepath)
    
    async def export_all_with_contacts(self) -> str:
        """Export all leads that have contacts found."""
        log.info('Exporting all leads with contacts')
        
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Lead)
                .where(Lead.status == LeadStatus.CONTACT_FOUND)
                .options(
                    selectinload(Lead.company).selectinload(Company.persons).selectinload(Person.contacts)
                )
                .order_by(Lead.created_at.desc())
            )
            leads = result.scalars().all()
        
        filepath = self._generate_excel(leads, suffix='all_contacts')
        
        log.info('Export completed', filepath=str(filepath), leads_count=len(leads))
        return str(filepath)
    
    def _generate_excel(self, leads: List[Lead], target_date: date = None, suffix: str = None) -> Path:
        """Generate Excel file from leads."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Лиды'
        
        # Style settings
        header_font = Font(bold=True, color='FFFFFF')
        header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Write headers
        for col, header in enumerate(self.HEADERS, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border
        
        # Write data
        for row, lead in enumerate(leads, 2):
            company = lead.company
            
            # Get LPR info
            lpr_name = ''
            lpr_position = ''
            phones = []
            
            if company and company.persons:
                # Find director first
                director = next((p for p in company.persons if p.is_director), None)
                if director:
                    lpr_name = director.full_name or ''
                    lpr_position = director.position or 'Директор'
                    phones = [c.phone for c in director.contacts]
                elif company.persons:
                    # Use first person with contacts
                    for person in company.persons:
                        if person.contacts:
                            lpr_name = person.full_name or ''
                            lpr_position = person.position or ''
                            phones = [c.phone for c in person.contacts]
                            break
            
            row_data = [
                lead.source.value if lead.source else '',
                lead.source_url or '',
                company.name if company else lead.raw_company_name or '',
                company.inn if company else '',
                company.ogrn if company else '',
                round(company.revenue / 1_000_000, 2) if company and company.revenue else '',
                company.employee_count if company else '',
                lpr_name,
                lpr_position,
                ', '.join(phones),
                company.legal_address if company else lead.raw_address or '',
                lead.status.value if lead.status else '',
                lead.created_at.strftime('%Y-%m-%d %H:%M') if lead.created_at else '',
            ]
            
            for col, value in enumerate(row_data, 1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = thin_border
                if col == 2:  # URL column
                    cell.hyperlink = value
                    cell.font = Font(color='0563C1', underline='single')
        
        # Adjust column widths
        column_widths = [12, 40, 35, 12, 15, 15, 12, 25, 20, 30, 40, 15, 18]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = width
        
        # Freeze header row
        ws.freeze_panes = 'A2'
        
        # Generate filename
        if target_date:
            filename = f'leads_{target_date.strftime("%Y%m%d")}.xlsx'
        elif suffix:
            filename = f'leads_{suffix}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        else:
            filename = f'leads_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        
        filepath = self.output_dir / filename
        wb.save(filepath)
        
        return filepath
