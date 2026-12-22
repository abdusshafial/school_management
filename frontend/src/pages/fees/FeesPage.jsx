import ModuleLayout from '../../components/shared/ModuleLayout'
import { currency, dateLabel, schoolDate } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { finance } from '../../routes/navigation'
import { column, enrollmentName, field, option, reference } from '../fields'

export default function FeesPage() {
  return <ModuleLayout title="Fees" description="Review invoices, balances and recorded payments."
    tabs={[['invoices', 'Invoices'], ['payments', 'Payments']]} />
}

const money = (key, label) => column(key, label, row => currency(row[key]))
const methodOptions = [option('cash', 'Cash'), option('bank', 'Bank transfer'), option('mobile', 'Mobile banking')]
const amount = { type: 'number', step: '0.01', min: '0.01' }

function InvoiceFilters({ value, change }) {
  return <div className="filters form-grid">
    <label>Balance<select value={value.balance_status ?? ''} onChange={event => change({ ...value, balance_status: event.target.value })}>
      <option value="">All balances</option>
      <option value="outstanding">Outstanding</option>
      <option value="overdue">Overdue</option>
      <option value="settled">Settled</option>
    </select></label>
  </div>
}

function PaymentFilters({ value, change }) {
  return <div className="filters form-grid">
    <label>Payment method<select value={value.method ?? ''} onChange={event => change({ ...value, method: event.target.value })}>
      <option value="">All payment methods</option>
      {methodOptions.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
    </select></label>
  </div>
}

export const feeRecords = {
  invoices: {
    path: 'fees/invoices/', title: 'Invoices', singular: 'invoice', write: finance,
    search: true, searchPlaceholder: 'Invoice reference, student name or ID', filters: InvoiceFilters,
    columns: [
      column('reference', 'Invoice'), column('student_name', 'Student'), column('description', 'Description'),
      column('due_on', 'Due date', row => dateLabel(row.due_on)), money('total', 'Total'), money('paid', 'Paid'),
      column('balance', 'Balance', row => {
        const balance = currency(row.balance)
        const tone = balance === '—' ? 'neutral' : Number(row.balance) > 0 ? 'warning' : 'positive'
        return <Status tone={tone}>{balance}</Status>
      }),
    ],
    fields: [
      field('reference', 'Invoice reference', { maxLength: 40, fixed: true }),
      reference('enrollment', 'Enrollment', 'enrollments/', { labelFor: enrollmentName, fixed: true }),
      field('description', 'Description', { maxLength: 160 }),
      field('total', 'Total (BDT)', { ...amount, fixed: true }), field('due_on', 'Due date', { type: 'date' }),
    ],
  },
  payments: {
    path: 'fees/payments/', title: 'Payments', singular: 'payment', write: finance, edit: false,
    search: true, searchPlaceholder: 'Payment, invoice or student', filters: PaymentFilters,
    detailsTitle: 'Payment receipt', detailsLabel: 'Receipt', details: payment => <PaymentReceipt payment={payment} />,
    columns: [
      column('reference', 'Payment reference'), column('invoice_reference', 'Invoice'),
      column('student_name', 'Student'), money('amount', 'Amount'),
      column('received_on', 'Received', row => dateLabel(row.received_on)),
      column('method', 'Method', row => methodOptions.find(item => item.value === row.method)?.label),
    ],
    fields: [
      reference('invoice', 'Invoice', 'fees/invoices/', {
        query: { balance_status: 'outstanding' },
        filterOptions: row => !row.voided_at,
        emptyOptions: 'No open invoices with a balance',
        labelFor: row => row.reference + ' / ' + row.student_name + ' / Due ' + currency(row.balance),
      }),
      field('reference', 'Payment reference', { maxLength: 50 }), field('amount', 'Amount (BDT)', amount),
      field('received_on', 'Received', { type: 'date', max: schoolDate, default: schoolDate }),
      field('method', 'Payment method', { type: 'select', options: methodOptions }),
    ],
  },
}

function PaymentReceipt({ payment }) {
  return <div className="receipt">
    <dl>
      <dt>Reference</dt><dd>{payment.reference}</dd>
      <dt>Invoice</dt><dd>{payment.invoice_reference}</dd>
      <dt>Student</dt><dd>{payment.student_name}</dd>
      <dt>Received</dt><dd>{dateLabel(payment.received_on)}</dd>
      <dt>Method</dt><dd>{methodOptions.find(item => item.value === payment.method)?.label}</dd>
      <dt>Amount</dt><dd>{currency(payment.amount)}</dd>
    </dl>
    <button className="button primary" onClick={() => window.print()}>Print receipt</button>
  </div>
}
