import { useEffect, useState } from 'react'
import { request } from './api'

const PAGE_SIZE = 20
const POST_LIMIT = 5000
const dateFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'short',
})

function Avatar({ username }) {
  return <span className="avatar" aria-hidden="true">{username.slice(0, 2).toUpperCase()}</span>
}

function AuthForm({ mode, onMode, onLogin }) {
  const registering = mode === 'register'
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const { username, email, password } = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      if (registering) {
        await request('/auth/register', { method: 'POST', body: { username, email, password } })
      }
      const user = await request('/auth/login', {
        method: 'POST',
        body: { username, password },
      })
      onLogin(user)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel account" id="account" onSubmit={submit}>
      <h2>{registering ? 'Create an account' : 'Sign in'}</h2>
      <div className="form-fields">
        <label>
          Username
          <input
            name="username"
            autoComplete="username"
            required
            minLength={registering ? 3 : 1}
            maxLength={32}
            pattern={registering ? '[A-Za-z0-9_]+' : undefined}
            title={registering ? 'Use letters, numbers, and underscores.' : undefined}
          />
        </label>
        {registering && (
          <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
        )}
        <label>
          Password
          <input name="password" type="password" required minLength={registering ? 8 : 1}
            maxLength={128} autoComplete={registering ? 'new-password' : 'current-password'} />
        </label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary full" disabled={busy}>
        {busy ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
      </button>
      <button className="text-button switch" type="button" disabled={busy}
        onClick={() => onMode(registering ? 'login' : 'register')}>
        {registering ? 'Already have an account? Sign in' : 'New here? Create an account'}
      </button>
    </form>
  )
}

function Composer({ user, onPublish }) {
  const [content, setContent] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!content.trim() || busy) return
    setBusy(true)
    try {
      if (await onPublish(content)) setContent('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel composer" onSubmit={submit}>
      <div className="composer-heading">
        <Avatar username={user.username} />
        <label htmlFor="post-content">Write a post</label>
      </div>
      <textarea id="post-content" value={content} maxLength={POST_LIMIT}
        onChange={(event) => setContent(event.target.value)}
        placeholder="What’s on your mind?" rows={3} disabled={busy} required />
      <div className="composer-footer">
        <span>{content.length.toLocaleString()} / {POST_LIMIT.toLocaleString()}</span>
        <button className="primary" disabled={busy || !content.trim()}>
          {busy ? 'Publishing…' : 'Publish post'}
        </button>
      </div>
    </form>
  )
}

function Feed({ posts, user, onDelete, deleting }) {
  return (
    <div className="panel post-list">
      {posts.map((post) => (
        <article className="post" key={post.id}>
          <Avatar username={post.username} />
          <div className="post-body">
            <div className="post-meta">
              <div>
                <h3>@{post.username}</h3>
                <time dateTime={post.created_at}>{dateFormat.format(new Date(post.created_at))}</time>
              </div>
              {post.user_id === user?.id && (
                <button className="text-button delete" type="button" disabled={deleting !== null}
                  aria-label={`Delete post by ${post.username}`}
                  onClick={() => onDelete(post.id)}>{deleting === post.id ? 'Deleting…' : 'Delete'}</button>
              )}
            </div>
            <p>{post.content}</p>
          </div>
        </article>
      ))}
    </div>
  )
}

export default function App() {
  const [user, setUser] = useState(null)
  const [authPending, setAuthPending] = useState(true)
  const [signingOut, setSigningOut] = useState(false)
  const [authMode, setAuthMode] = useState('login')
  const [posts, setPosts] = useState([])
  const [feedState, setFeedState] = useState({ loading: true, error: '' })
  const [page, setPage] = useState(0)
  const [revision, setRevision] = useState(0)
  const [message, setMessage] = useState(null)
  const [deleting, setDeleting] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    setFeedState({ loading: true, error: '' })
    request(`/posts?limit=${PAGE_SIZE + 1}&offset=${page * PAGE_SIZE}`, {
      signal: controller.signal,
    }).then((result) => {
      setPosts(result)
      setFeedState({ loading: false, error: '' })
    }).catch((error) => {
      if (error.name !== 'AbortError') setFeedState({ loading: false, error: error.message })
    })
    return () => controller.abort()
  }, [page, revision])

  useEffect(() => {
    const controller = new AbortController()
    sessionStorage.removeItem('commonplace-token')
    request('/auth/me', { signal: controller.signal })
      .then(setUser)
      .catch((error) => {
        if (error.name !== 'AbortError' && error.status !== 401) {
          setMessage({ error: true, text: error.message })
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setAuthPending(false)
      })
    return () => controller.abort()
  }, [])

  function signIn(profile) {
    setUser(profile)
    setMessage(null)
  }

  function clearProfile() {
    setUser(null)
    setAuthMode('login')
    setMessage(null)
  }

  async function signOut() {
    setSigningOut(true)
    setMessage(null)
    try {
      await request('/auth/logout', { method: 'POST' })
      clearProfile()
    } catch (error) {
      setMessage({ error: true, text: error.message })
    } finally {
      setSigningOut(false)
    }
  }

  function mutationError(error) {
    if (error.status === 401) {
      clearProfile()
      setMessage({ error: true, text: 'Your session expired. Sign in again.' })
      return
    }
    setMessage({ error: true, text: error.message })
  }

  async function publish(content) {
    setMessage(null)
    try {
      await request('/posts', { method: 'POST', body: { content } })
      setPage(0)
      setRevision((value) => value + 1)
      setMessage({ text: 'Post published.' })
      return true
    } catch (error) {
      mutationError(error)
      return false
    }
  }

  async function remove(id) {
    if (!window.confirm('Delete this post?')) return
    setDeleting(id)
    setMessage(null)
    try {
      await request(`/posts/${id}`, { method: 'DELETE' })
      if (page > 0 && posts.length === 1) setPage(page - 1)
      setRevision((value) => value + 1)
      setMessage({ text: 'Post deleted.' })
    } catch (error) {
      mutationError(error)
      if (error.status === 404) setRevision((value) => value + 1)
    } finally {
      setDeleting(null)
    }
  }

  return (
    <>
      <header className="masthead">
        <div className="masthead-inner">
          <a className="brand" href="/" aria-label="Commonplace home">
            <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
            Commonplace
          </a>
          {user ? <span className="handle">@{user.username}</span> : !authPending && (
            <a className="outline" href="#account" onClick={() => setAuthMode('login')}>Sign in</a>
          )}
        </div>
      </header>
      <main className="layout">
        <div className="intro">
          <h1>Shared feed<span>.</span></h1>
          <p>Share text posts and catch up on what others are writing.</p>
        </div>
        <div className="feed">
          {user && <Composer user={user} onPublish={publish} />}
          {message && <p className={`notice ${message.error ? 'error' : ''}`}
            role={message.error ? 'alert' : 'status'}>{message.text}</p>}
          <div className="section-heading">
            <h2>Latest posts</h2>
            <button className="text-button" type="button" disabled={feedState.loading}
              onClick={() => setRevision((value) => value + 1)}>Refresh</button>
          </div>
          {feedState.loading ? <p className="panel empty" role="status">Loading posts…</p>
            : feedState.error ? <p className="panel empty error" role="alert">{feedState.error}</p>
            : posts.length ? <Feed posts={posts.slice(0, PAGE_SIZE)} user={user} onDelete={remove} deleting={deleting} />
            : <p className="panel empty">{page ? 'No more posts.' : 'There are no posts yet.'}</p>}
          {(page > 0 || posts.length > PAGE_SIZE) && (
            <nav className="pagination" aria-label="Feed pages">
              <button className="outline" disabled={page === 0 || feedState.loading}
                onClick={() => setPage(page - 1)}>Newer</button>
              <span>Page {page + 1}</span>
              <button className="outline" disabled={posts.length <= PAGE_SIZE || feedState.loading || Boolean(feedState.error)}
                onClick={() => setPage(page + 1)}>Older</button>
            </nav>
          )}
        </div>
        <aside className="sidebar" aria-label="Account">
          {authPending ? <p className="panel empty" role="status">Checking your session…</p>
            : user ? (
              <div className="panel account">
                <h2>Your profile</h2>
                <div className="profile">
                  <Avatar username={user.username} />
                  <div><strong>@{user.username}</strong><p>{user.email}</p></div>
                </div>
                <button className="outline full" type="button" onClick={signOut} disabled={signingOut}>
                  {signingOut ? 'Signing out…' : 'Sign out'}
                </button>
              </div>
            ) : <AuthForm key={authMode} mode={authMode} onMode={setAuthMode} onLogin={signIn} />}
        </aside>
      </main>
      <footer className="site-footer">
        <a href="https://github.com/joel-baby/social-media">View source on GitHub</a>
      </footer>
    </>
  )
}
