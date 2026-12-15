import ModuleLayout from '../../components/shared/ModuleLayout'
import { dateLabel } from '../../components/shared/format'
import { office } from '../../routes/navigation'
import { column, field, reference } from '../fields'

export default function AcademicPage() {
  return <ModuleLayout title="Academics" description="Manage school years, classes, sections and subjects."
    tabs={[['years', 'School years'], ['classes', 'Classes'], ['sections', 'Sections'], ['subjects', 'Subjects']]} />
}

const name = field('name', 'Name', { maxLength: 80 })
const classField = reference('grade', 'Class', 'academic/classes/', { fixed: true })

export const academicRecords = {
  years: {
    path: 'academic/years/', title: 'School years', singular: 'school year', write: office,
    validate: ({ starts_on, ends_on }) => ends_on < starts_on
      ? { ends_on: 'Use a date on or after the start date.' } : {},
    columns: [column('name', 'Name'), column('starts_on', 'Start date', row => dateLabel(row.starts_on)), column('ends_on', 'End date', row => dateLabel(row.ends_on))],
    fields: [field('name', 'Name', { maxLength: 30 }), field('starts_on', 'Start date', { type: 'date' }), field('ends_on', 'End date', { type: 'date' })],
  },
  classes: {
    path: 'academic/classes/', title: 'Classes', singular: 'class', write: office, search: true, removable: true,
    columns: [column('name', 'Class'), column('rank', 'Promotion order')],
    fields: [field('name', 'Name', { maxLength: 60 }), field('rank', 'Promotion order', { type: 'number', step: '1', min: '0', max: 32767, required: false })],
  },
  sections: {
    path: 'academic/sections/', title: 'Sections', singular: 'section', write: office, search: true, removable: true,
    columns: [column('label', 'Section'), column('teachers', 'Assigned teachers', row => row.teachers?.length ?? '—')],
    fields: [
      reference('year', 'School year', 'academic/years/', { fixed: true }), classField,
      field('name', 'Section name', { maxLength: 40 }),
      field('teachers', 'Teachers', { type: 'multi', from: 'auth/directory/', query: { role: 'teacher' }, required: false }),
    ],
  },
  subjects: {
    path: 'academic/subjects/', title: 'Subjects', singular: 'subject', write: office, search: true, removable: true,
    columns: [column('name', 'Subject'), column('code', 'Code'), column('class_label', 'Class')],
    fields: [name, field('code', 'Code', { maxLength: 20, required: false, emptyAsNull: true, trim: true }), classField],
  },
}
