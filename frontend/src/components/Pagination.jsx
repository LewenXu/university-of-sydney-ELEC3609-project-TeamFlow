import { FiChevronLeft, FiChevronRight } from 'react-icons/fi'

export default function Pagination({ page = 1, totalPages = 1, count = 0, onChange }) {
  return (
    <div className="pagination">
      <span>{count.toLocaleString()} records</span>
      <div>
        <button
          className="icon-button"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
          aria-label="Previous page"
        >
          <FiChevronLeft />
        </button>
        <span className="page-chip">{page}</span>
        <span className="page-total">of {Math.max(1, totalPages)}</span>
        <button
          className="icon-button"
          disabled={page >= totalPages}
          onClick={() => onChange(page + 1)}
          aria-label="Next page"
        >
          <FiChevronRight />
        </button>
      </div>
    </div>
  )
}
