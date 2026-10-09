import { Component } from 'react'
import LoadError from './LoadError.jsx'


export default class AppErrorBoundary extends Component {
  state = { error: null }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error('TeamFlow render error', error, info)
  }

  render() {
    if (this.state.error) {
      return (
        <main className="app-error-page">
          <LoadError
            message="An unexpected display error occurred. Reload the page to restore the application."
            onRetry={() => window.location.reload()}
          />
        </main>
      )
    }
    return this.props.children
  }
}
