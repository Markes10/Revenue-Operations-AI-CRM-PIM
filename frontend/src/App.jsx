import {
  startTransition,
  useCallback,
  useDeferredValue,
  useEffect,
  useMemo,
  useState,
} from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Bot,
  Boxes,
  CircleAlert,
  Clock3,
  Database,
  LayoutDashboard,
  PackagePlus,
  RefreshCw,
  Search,
  Sparkles,
  Store,
  Users,
} from "lucide-react";

const initialProductForm = {
  name: "",
  sku: "",
  price: "",
  category: "",
  description: "",
  tags: "",
  attributes: "",
  sync_to_woocommerce: false,
};

const initialCustomerForm = {
  name: "",
  email: "",
  segment: "growth",
  status: "active",
};

const initialOrderForm = {
  customer_id: "",
  items: "",
  total: "",
  status: "completed",
};

const starterMessages = [
  {
    role: "assistant",
    content:
      "You can ask for churn signals, catalog gaps, product matches, or next-best actions. I will use the live CRM and product context that is already loaded in the workspace.",
  },
];

const assistantPrompts = [
  "Which customer needs a retention play this week?",
  "Summarize the top revenue opportunities in the current catalog.",
  "Which segment looks most at risk based on recent orders?",
];

const searchPrompts = [
  "wireless headset for remote teams",
  "desk lighting for focused work",
  "starter bundle for new subscribers",
];

const navigationItems = [
  {
    path: "/overview",
    label: "Overview",
    description: "System pulse, snapshots, and fast entry points.",
    heading: "Operations overview",
    subheading: "A calmer front door into CRM, catalog, search, and assistant workflows.",
    icon: LayoutDashboard,
  },
  {
    path: "/assistant",
    label: "Assistant",
    description: "Ask for summaries, recommendations, and follow-ups.",
    heading: "Assistant workspace",
    subheading: "Keep the conversation focused in its own lane, with prompts and recent actions close by.",
    icon: Sparkles,
  },
  {
    path: "/crm",
    label: "CRM",
    description: "Customers, orders, insight, and decision support.",
    heading: "CRM workspace",
    subheading: "Review accounts, capture demand, and act on retention signals without leaving the page.",
    icon: Users,
  },
  {
    path: "/catalog",
    label: "Catalog",
    description: "Product onboarding and the live directory.",
    heading: "Catalog workspace",
    subheading: "Create products, review sync output, and keep the catalog readable as it grows.",
    icon: Boxes,
  },
  {
    path: "/search",
    label: "Search",
    description: "Semantic retrieval across the indexed catalog.",
    heading: "Search workspace",
    subheading: "Run intent-based product lookups without mixing search into every other task.",
    icon: Search,
  },
];

async function apiRequest(path, options = {}) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 20000);

  try {
    const response = await fetch(path, {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      signal: controller.signal,
      ...options,
    });

    if (!response.ok) {
      let detail = "Request failed";
      try {
        const body = await response.json();
        detail = body.detail || body.message || detail;
      } catch {
        detail = response.statusText || detail;
      }
      throw new Error(detail);
    }

    return response.json();
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error("The request timed out. Check whether the backend is running.");
    }
    throw error;
  } finally {
    window.clearTimeout(timeoutId);
  }
}

function parseAttributes(value) {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .reduce((accumulator, line) => {
      const [key, ...rest] = line.split(":");
      if (key && rest.length) {
        accumulator[key.trim()] = rest.join(":").trim();
      }
      return accumulator;
    }, {});
}

function parseItems(value) {
  return value
    .split(/[\n,]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatCurrency(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "$0.00";
  }

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(Number(value));
}

function formatDateTime(value) {
  if (!value) {
    return "Not available";
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }

  return parsed.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function compactList(items) {
  return items.filter(Boolean).join(", ") || "No items yet";
}

function getTone(value) {
  if (!value) {
    return "neutral";
  }

  const normalized = String(value).toLowerCase();

  if (
    normalized.includes("error") ||
    normalized.includes("high") ||
    normalized.includes("offline") ||
    normalized.includes("unavailable") ||
    normalized.includes("disconnected")
  ) {
    return "danger";
  }

  if (
    normalized.includes("warning") ||
    normalized.includes("disabled") ||
    normalized.includes("demo") ||
    normalized.includes("starting") ||
    normalized.includes("checking") ||
    normalized.includes("fallback") ||
    normalized.includes("degraded") ||
    normalized.includes("mongomock") ||
    normalized.includes("mock")
  ) {
    return "warning";
  }

  if (normalized.includes("success") || normalized.includes("live") || normalized.includes("ready")) {
    return "success";
  }

  if (normalized === "mongodb" || normalized === "groq" || normalized === "ok" || normalized === "configured") {
    return "success";
  }

  return "neutral";
}

function getRuntimeState(health, booting) {
  if (!health) {
    return {
      label: booting ? "Starting" : "Unavailable",
      tone: booting ? "warning" : "danger",
    };
  }

  switch (health.runtime_mode) {
    case "live":
      return { label: "Live ready", tone: "success" };
    case "demo":
      return { label: "Demo mode", tone: "warning" };
    case "degraded":
      return { label: "Fallback active", tone: "warning" };
    case "local":
      return { label: "Local mode", tone: "neutral" };
    default:
      return { label: "Unavailable", tone: "danger" };
  }
}

function getCurrentPage(pathname) {
  return (
    navigationItems.find((item) => pathname === item.path || pathname.startsWith(`${item.path}/`)) ||
    navigationItems[0]
  );
}

function useWorkspaceData() {
  const [health, setHealth] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [searchQuery, setSearchQuery] = useState("wireless headset for remote teams");
  const [searchResults, setSearchResults] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [chatMessages, setChatMessages] = useState(starterMessages);
  const [selectedCustomerId, setSelectedCustomerId] = useState("");
  const [customerInsight, setCustomerInsight] = useState(null);
  const [customerDecision, setCustomerDecision] = useState(null);
  const [productForm, setProductForm] = useState(initialProductForm);
  const [customerForm, setCustomerForm] = useState(initialCustomerForm);
  const [orderForm, setOrderForm] = useState(initialOrderForm);
  const [agentResult, setAgentResult] = useState(null);
  const [catalogFilter, setCatalogFilter] = useState("");
  const [activityFeed, setActivityFeed] = useState([]);
  const [error, setError] = useState("");
  const [pendingAction, setPendingAction] = useState("");
  const [booting, setBooting] = useState(true);
  const [lastSyncedAt, setLastSyncedAt] = useState("");

  const deferredCatalogFilter = useDeferredValue(catalogFilter.trim().toLowerCase());

  const visibleProducts = useMemo(
    () =>
      products.filter((product) => {
        if (!deferredCatalogFilter) {
          return true;
        }

        const haystack = [
          product.name,
          product.category,
          product.sku,
          product.description,
          ...(product.tags || []),
        ]
          .join(" ")
          .toLowerCase();

        return haystack.includes(deferredCatalogFilter);
      }),
    [products, deferredCatalogFilter],
  );

  const selectedCustomer = useMemo(
    () => customers.find((customer) => customer.id === selectedCustomerId) || null,
    [customers, selectedCustomerId],
  );

  const selectedCustomerOrders = useMemo(
    () => orders.filter((order) => order.customer_id === selectedCustomerId),
    [orders, selectedCustomerId],
  );

  const pushActivity = useCallback((title, detail, tone = "neutral") => {
    const timestamp = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });

    setActivityFeed((previous) =>
      [
        {
          id: `${Date.now()}-${Math.random()}`,
          title,
          detail,
          tone,
          timestamp,
        },
        ...previous,
      ].slice(0, 10),
    );
  }, []);

  const loadDashboard = useCallback(async () => {
    setBooting(true);
    setError("");

    try {
      const [healthResponse, customerResponse, productResponse, orderResponse] = await Promise.all([
        apiRequest("/api/health"),
        apiRequest("/api/crm/customers"),
        apiRequest("/api/pim/products"),
        apiRequest("/api/crm/orders"),
      ]);

      startTransition(() => {
        setHealth(healthResponse);
        setCustomers(customerResponse.items);
        setProducts(productResponse.items);
        setOrders(orderResponse.items);

        const customerStillExists = customerResponse.items.some((item) => item.id === selectedCustomerId);
        const fallbackCustomerId = customerResponse.items[0]?.id || "";
        const nextCustomerId = customerStillExists ? selectedCustomerId : fallbackCustomerId;

        setSelectedCustomerId(nextCustomerId);
        setOrderForm((previous) => ({
          ...previous,
          customer_id: previous.customer_id || nextCustomerId,
        }));
      });

      setLastSyncedAt(
        new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      );
    } catch (requestError) {
      setError(requestError.message);
      pushActivity("Refresh failed", requestError.message, "error");
    } finally {
      setBooting(false);
    }
  }, [pushActivity, selectedCustomerId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!selectedCustomerId) {
      setCustomerInsight(null);
      setCustomerDecision(null);
      return;
    }

    setOrderForm((previous) => ({
      ...previous,
      customer_id: selectedCustomerId,
    }));

    async function loadCustomerContext() {
      try {
        const [insightResponse, decisionResponse] = await Promise.all([
          apiRequest(`/api/crm/customers/${selectedCustomerId}/insight`),
          apiRequest(`/api/crm/customers/${selectedCustomerId}/decision`),
        ]);

        startTransition(() => {
          setCustomerInsight(insightResponse);
          setCustomerDecision(decisionResponse);
        });
      } catch (requestError) {
        setError(requestError.message);
        pushActivity("Customer context failed", requestError.message, "error");
      }
    }

    loadCustomerContext();
  }, [pushActivity, selectedCustomerId]);

  const runAction = useCallback(
    async (label, callback) => {
      setPendingAction(label);
      setError("");

      try {
        await callback();
      } catch (requestError) {
        setError(requestError.message);
        pushActivity(label, requestError.message, "error");
      } finally {
        setPendingAction("");
      }
    },
    [pushActivity],
  );

  const runSearch = useCallback(
    async (query) => {
      const trimmedQuery = query.trim();
      if (!trimmedQuery) {
        return;
      }

      setSearchQuery(trimmedQuery);

      await runAction("Running semantic search", async () => {
        const response = await apiRequest("/api/search/products", {
          method: "POST",
          body: JSON.stringify({ query: trimmedQuery, limit: 5, minimum_score: 0.1 }),
        });

        setSearchResults(response.items);
        pushActivity(
          "Semantic search completed",
          response.items.length
            ? `Top match: ${response.items[0].metadata.name}`
            : "No strong catalog matches were returned.",
          response.items.length ? "success" : "neutral",
        );
      });
    },
    [pushActivity, runAction],
  );

  const handleSearch = useCallback(
    async (event) => {
      event.preventDefault();
      await runSearch(searchQuery);
    },
    [runSearch, searchQuery],
  );

  const sendChatMessage = useCallback(
    async (rawMessage) => {
      const outgoingMessage = rawMessage.trim();
      if (!outgoingMessage) {
        return;
      }

      setChatMessages((previous) => [...previous, { role: "user", content: outgoingMessage }]);
      setChatInput("");

      await runAction("Sending assistant request", async () => {
        const response = await apiRequest("/api/chat/message", {
          method: "POST",
          body: JSON.stringify({ message: outgoingMessage }),
        });

        setChatMessages((previous) => [...previous, { role: "assistant", content: response.answer }]);
        pushActivity("Assistant responded", outgoingMessage, "success");
      });
    },
    [pushActivity, runAction],
  );

  const handleChat = useCallback(
    async (event) => {
      event.preventDefault();
      await sendChatMessage(chatInput);
    },
    [chatInput, sendChatMessage],
  );

  const handleCustomerSubmit = useCallback(
    async (event) => {
      event.preventDefault();

      await runAction("Creating customer", async () => {
        const response = await apiRequest("/api/crm/customers", {
          method: "POST",
          body: JSON.stringify(customerForm),
        });

        setCustomerForm(initialCustomerForm);
        setSelectedCustomerId(response.id);
        pushActivity("Customer created", `${response.name} was added to CRM.`, "success");
        await loadDashboard();
      });
    },
    [customerForm, loadDashboard, pushActivity, runAction],
  );

  const handleOrderSubmit = useCallback(
    async (event) => {
      event.preventDefault();

      await runAction("Recording order", async () => {
        const response = await apiRequest("/api/crm/orders", {
          method: "POST",
          body: JSON.stringify({
            customer_id: orderForm.customer_id,
            items: parseItems(orderForm.items),
            total: Number(orderForm.total),
            status: orderForm.status,
          }),
        });

        setOrderForm((previous) => ({
          ...initialOrderForm,
          customer_id: previous.customer_id,
        }));
        pushActivity(
          "Order captured",
          `${formatCurrency(response.total)} booked for the selected customer.`,
          "success",
        );
        await loadDashboard();
      });
    },
    [loadDashboard, orderForm, pushActivity, runAction],
  );

  const handleProductSubmit = useCallback(
    async (event) => {
      event.preventDefault();

      await runAction("Running onboarding workflow", async () => {
        const response = await apiRequest("/api/agent/products/onboard", {
          method: "POST",
          body: JSON.stringify({
            name: productForm.name,
            sku: productForm.sku,
            price: Number(productForm.price),
            category: productForm.category || null,
            description: productForm.description || null,
            tags: productForm.tags
              .split(",")
              .map((tag) => tag.trim())
              .filter(Boolean),
            attributes: parseAttributes(productForm.attributes),
            sync_to_woocommerce: productForm.sync_to_woocommerce,
          }),
        });

        setAgentResult(response);
        setProductForm(initialProductForm);
        pushActivity(
          "Product workflow completed",
          `${response.product.name} saved with ${response.sync_status.status} WooCommerce sync.`,
          response.sync_status.status === "error" ? "error" : "success",
        );
        await loadDashboard();
      });
    },
    [loadDashboard, productForm, pushActivity, runAction],
  );

  const totalRevenue = useMemo(
    () => orders.reduce((sum, order) => sum + Number(order.total || 0), 0),
    [orders],
  );

  const recentCustomers = useMemo(() => customers.slice(0, 5), [customers]);
  const recentProducts = useMemo(() => visibleProducts.slice(0, 6), [visibleProducts]);

  const isBusy = booting || Boolean(pendingAction);
  const runtimeState = getRuntimeState(health, booting);
  const runtimeMode = runtimeState.label;
  const runtimeTone = runtimeState.tone;
  const databaseMode = health?.database?.backend || (booting ? "Starting" : "Unavailable");
  const wooMode = health?.integrations?.woocommerce?.mode || (booting ? "Checking" : "Disabled");
  const apiStatus = health?.status || (booting ? "Starting" : "Unavailable");

  return {
    activityFeed,
    agentResult,
    booting,
    catalogFilter,
    chatInput,
    chatMessages,
    customerDecision,
    customerForm,
    customerInsight,
    customers,
    databaseMode,
    error,
    handleChat,
    handleCustomerSubmit,
    handleOrderSubmit,
    handleProductSubmit,
    handleSearch,
    health,
    isBusy,
    lastSyncedAt,
    loadDashboard,
    orderForm,
    orders,
    pendingAction,
    productForm,
    products,
    recentCustomers,
    recentProducts,
    runSearch,
    runtimeMode,
    runtimeTone,
    searchQuery,
    searchResults,
    selectedCustomer,
    selectedCustomerId,
    selectedCustomerOrders,
    sendChatMessage,
    setCatalogFilter,
    setChatInput,
    setCustomerForm,
    setOrderForm,
    setProductForm,
    setSearchQuery,
    setSelectedCustomerId,
    totalRevenue,
    apiStatus,
    visibleProducts,
    wooMode,
  };
}

function AppShell({ workspace, children }) {
  const location = useLocation();
  const currentPage = getCurrentPage(location.pathname);
  const pageMetrics = getPageMetrics(currentPage.path, workspace);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <p className="eyebrow">Revenue operations</p>
          <h1>AI CRM + PIM</h1>
          <p className="brand-copy">
            Separate workspaces for the assistant, CRM, catalog management, and search so each task has room to breathe.
          </p>
        </div>

        <nav className="nav-stack" aria-label="Primary">
          {navigationItems.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
              >
                <span className="nav-icon">
                  <Icon size={18} />
                </span>
                <span className="nav-copy">
                  <strong>{item.label}</strong>
                  <small>{item.description}</small>
                </span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-section">
          <div className="sidebar-section__head">
            <span className="eyebrow">System</span>
            <Activity size={16} />
          </div>

          <div className="status-list">
            <StatusRow label="Runtime" value={workspace.runtimeMode} tone={workspace.runtimeTone} />
            <StatusRow label="Database" value={workspace.databaseMode} tone={getTone(workspace.databaseMode)} />
            <StatusRow label="WooCommerce" value={workspace.wooMode} tone={getTone(workspace.wooMode)} />
            <StatusRow label="Last sync" value={workspace.lastSyncedAt || "No sync yet"} tone="neutral" />
          </div>
        </div>

        <div className="sidebar-note">
          <Clock3 size={16} />
          <span>{workspace.isBusy ? workspace.pendingAction || "Working" : "Workspace ready"}</span>
        </div>
      </aside>

      <div className="workspace">
        <header className="page-hero">
          <div className="page-hero__copy">
            <p className="eyebrow">{currentPage.label}</p>
            <h2>{currentPage.heading}</h2>
            <p>{currentPage.subheading}</p>
          </div>

          <div className="page-hero__meta">
            <div className="hero-actions">
              <StatusBadge
                label={workspace.apiStatus}
                tone={workspace.health?.status === "ok" ? "success" : getTone(workspace.apiStatus)}
              />
              <button
                type="button"
                className="secondary-button icon-button"
                onClick={workspace.loadDashboard}
                disabled={workspace.isBusy}
              >
                <RefreshCw size={16} />
                <span>Refresh</span>
              </button>
            </div>

            <div className="hero-metrics">
              {pageMetrics.map((item) => (
                <div key={item.label} className="hero-metric">
                  <span>{item.label}</span>
                  <strong>{item.value}</strong>
                </div>
              ))}
            </div>
          </div>
        </header>

        {workspace.error ? (
          <div className="banner error-banner" role="alert">
            <CircleAlert size={18} />
            <span>{workspace.error}</span>
          </div>
        ) : null}

        {workspace.isBusy && workspace.pendingAction ? (
          <div className="banner info-banner">
            <RefreshCw size={18} />
            <span>{workspace.pendingAction}</span>
          </div>
        ) : null}

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}

function getPageMetrics(path, workspace) {
  if (path === "/assistant") {
    return [
      { label: "Messages", value: String(workspace.chatMessages.length) },
      { label: "Provider", value: workspace.health?.ai_provider || "Unavailable" },
      { label: "Last sync", value: workspace.lastSyncedAt || "No sync yet" },
    ];
  }

  if (path === "/crm") {
    return [
      { label: "Customers", value: String(workspace.customers.length) },
      { label: "Orders", value: String(workspace.orders.length) },
      { label: "Revenue", value: formatCurrency(workspace.totalRevenue) },
    ];
  }

  if (path === "/catalog") {
    return [
      { label: "Products", value: String(workspace.products.length) },
      { label: "Visible", value: String(workspace.visibleProducts.length) },
      { label: "Sync mode", value: workspace.wooMode },
    ];
  }

  if (path === "/search") {
    return [
      { label: "Indexed", value: String(workspace.products.length) },
      { label: "Results", value: String(workspace.searchResults.length) },
      { label: "Query", value: workspace.searchQuery ? "Ready" : "Empty" },
    ];
  }

  return [
    { label: "Customers", value: String(workspace.customers.length) },
    { label: "Products", value: String(workspace.products.length) },
    { label: "Revenue", value: formatCurrency(workspace.totalRevenue) },
  ];
}

function Panel({ title, description, actions, className = "", children }) {
  return (
    <section className={`panel ${className}`.trim()}>
      <div className="panel-head">
        <div>
          <h3>{title}</h3>
          {description ? <p>{description}</p> : null}
        </div>
        {actions ? <div className="panel-actions">{actions}</div> : null}
      </div>
      {children}
    </section>
  );
}

function StatusBadge({ label, tone = "neutral" }) {
  return <span className={`status-badge ${tone}`}>{label}</span>;
}

function StatusRow({ label, value, tone = "neutral" }) {
  return (
    <div className="status-row">
      <span>{label}</span>
      <StatusBadge label={value} tone={tone} />
    </div>
  );
}

function OverviewPage({ workspace }) {
  const systemRows = [
    {
      label: "API status",
      value: workspace.apiStatus,
      tone: workspace.health?.status === "ok" ? "success" : getTone(workspace.apiStatus),
      icon: Activity,
    },
    {
      label: "Database",
      value: workspace.databaseMode,
      tone: getTone(workspace.databaseMode),
      icon: Database,
    },
    {
      label: "Commerce sync",
      value: workspace.wooMode,
      tone: getTone(workspace.wooMode),
      icon: Store,
    },
    {
      label: "Assistant",
      value: workspace.health?.ai_provider || "Unavailable",
      tone: getTone(workspace.health?.ai_provider || "Unavailable"),
      icon: Bot,
    },
  ];

  return (
    <div className="page-grid page-grid--overview">
      <section className="metric-grid">
        <article className="metric-card">
          <span>Customers</span>
          <strong>{workspace.customers.length}</strong>
          <small>Tracked accounts</small>
        </article>
        <article className="metric-card">
          <span>Orders</span>
          <strong>{workspace.orders.length}</strong>
          <small>Recent demand signals</small>
        </article>
        <article className="metric-card">
          <span>Products</span>
          <strong>{workspace.products.length}</strong>
          <small>Indexed catalog records</small>
        </article>
        <article className="metric-card">
          <span>Revenue</span>
          <strong>{formatCurrency(workspace.totalRevenue)}</strong>
          <small>Based on recorded orders</small>
        </article>
      </section>

      <Panel
        title="Workspaces"
        description="Each function now has its own page, so the app is easier to navigate and easier to use repeatedly."
        className="panel--span-2"
      >
        <div className="workspace-links">
          {navigationItems
            .filter((item) => item.path !== "/overview")
            .map((item) => {
              const Icon = item.icon;

              return (
                <Link key={item.path} to={item.path} className="workspace-link">
                  <span className="workspace-link__icon">
                    <Icon size={18} />
                  </span>
                  <div className="workspace-link__copy">
                    <strong>{item.label}</strong>
                    <p>{item.description}</p>
                  </div>
                  <ArrowRight size={16} />
                </Link>
              );
            })}
        </div>
      </Panel>

      <Panel title="Runtime activity" description="Latest actions and system feedback.">
        <div className="stack-list">
          {workspace.activityFeed.length === 0 ? (
            <p className="empty-copy">The timeline will fill as searches, chats, and workflows run.</p>
          ) : (
            workspace.activityFeed.slice(0, 5).map((item) => (
              <div key={item.id} className="list-row">
                <div>
                  <strong>{item.title}</strong>
                  <p>{item.detail}</p>
                </div>
                <small>{item.timestamp}</small>
              </div>
            ))
          )}
        </div>
      </Panel>

      <Panel title="System readiness" description="A quick read on health and integration status.">
        <div className="info-rows">
          {systemRows.map((item) => {
            const Icon = item.icon;

            return (
              <div key={item.label} className="info-row">
                <div className="info-row__label">
                  <Icon size={16} />
                  <span>{item.label}</span>
                </div>
                <StatusBadge label={item.value} tone={item.tone} />
              </div>
            );
          })}
        </div>
      </Panel>

      <Panel title="Recent customers" description="A quick CRM snapshot without opening the full workspace.">
        <div className="stack-list">
          {workspace.recentCustomers.length === 0 ? (
            <p className="empty-copy">No customers are available yet.</p>
          ) : (
            workspace.recentCustomers.map((customer) => (
              <div key={customer.id} className="list-row">
                <div>
                  <strong>{customer.name}</strong>
                  <p>{customer.email}</p>
                </div>
                <small>{customer.segment}</small>
              </div>
            ))
          )}
        </div>
      </Panel>

      <Panel title="Recent products" description="A trimmed catalog preview from the current index.">
        <div className="stack-list">
          {workspace.recentProducts.length === 0 ? (
            <p className="empty-copy">No products are available yet.</p>
          ) : (
            workspace.recentProducts.map((product) => (
              <div key={product.id} className="list-row">
                <div>
                  <strong>{product.name}</strong>
                  <p>
                    {product.category || "General"} | SKU {product.sku}
                  </p>
                </div>
                <small>{formatCurrency(product.price)}</small>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}

function AssistantPage({ workspace }) {
  return (
    <div className="page-grid page-grid--assistant">
      <Panel
        title="Conversation"
        description="Keep assistant work in one place instead of mixing it into the operational forms."
        className="panel--chat"
      >
        <div className="chat-feed">
          {workspace.chatMessages.map((message, index) => (
            <article key={`${message.role}-${index}`} className={`chat-bubble ${message.role}`}>
              <span>{message.role}</span>
              <p>{message.content}</p>
            </article>
          ))}
        </div>

        <form className="form-stack" onSubmit={workspace.handleChat}>
          <label className="field">
            <span>Prompt</span>
            <textarea
              value={workspace.chatInput}
              onChange={(event) => workspace.setChatInput(event.target.value)}
              placeholder="Which account needs a retention play this week?"
              rows={5}
            />
          </label>

          <div className="form-actions">
            <button type="submit" disabled={workspace.isBusy}>
              <Sparkles size={16} />
              <span>Send message</span>
            </button>
          </div>
        </form>
      </Panel>

      <Panel title="Prompt starters" description="Useful jumping-off points for common asks.">
        <div className="shortcut-list">
          {assistantPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="shortcut-button"
              onClick={() => workspace.sendChatMessage(prompt)}
              disabled={workspace.isBusy}
            >
              <Sparkles size={15} />
              <span>{prompt}</span>
            </button>
          ))}
        </div>
      </Panel>

      <Panel title="Recent activity" description="Assistant requests show up alongside the rest of the workspace timeline.">
        <div className="stack-list">
          {workspace.activityFeed.length === 0 ? (
            <p className="empty-copy">No assistant activity yet.</p>
          ) : (
            workspace.activityFeed.slice(0, 6).map((item) => (
              <div key={item.id} className="list-row">
                <div>
                  <strong>{item.title}</strong>
                  <p>{item.detail}</p>
                </div>
                <small>{item.timestamp}</small>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}

function CrmPage({ workspace }) {
  const insightMetrics = workspace.customerInsight?.metrics;
  const decisionTone = getTone(workspace.customerDecision?.recommendation?.priority);

  return (
    <div className="page-grid page-grid--crm">
      <Panel
        title="Customer focus"
        description="Choose a customer and keep the insight, metrics, and recommendation together."
        className="panel--span-2"
      >
        <div className="toolbar">
          <label className="field field--grow">
            <span>Focus customer</span>
            <select
              value={workspace.selectedCustomerId}
              onChange={(event) => workspace.setSelectedCustomerId(event.target.value)}
            >
              {workspace.customers.length === 0 ? <option value="">No customers yet</option> : null}
              {workspace.customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.name}
                </option>
              ))}
            </select>
          </label>

          <div className="pill-row">
            <StatusBadge
              label={workspace.selectedCustomer?.segment || "No segment"}
              tone="neutral"
            />
            <StatusBadge
              label={workspace.selectedCustomer?.status || "No status"}
              tone={workspace.selectedCustomer?.status === "active" ? "success" : "warning"}
            />
          </div>
        </div>

        <div className="split-content">
          <div className="content-block">
            <h4>Snapshot</h4>
            <p>{workspace.customerInsight?.insight || "Insight appears after a customer is selected."}</p>
            <div className="inline-metrics">
              <div>
                <span>Orders</span>
                <strong>{insightMetrics?.order_count ?? 0}</strong>
              </div>
              <div>
                <span>Total spend</span>
                <strong>{formatCurrency(insightMetrics?.total_spend ?? 0)}</strong>
              </div>
              <div>
                <span>Average order</span>
                <strong>{formatCurrency(insightMetrics?.average_order_value ?? 0)}</strong>
              </div>
              <div>
                <span>Days since order</span>
                <strong>{insightMetrics?.days_since_last_order ?? "-"}</strong>
              </div>
            </div>
          </div>

          <div className={`decision-callout ${decisionTone}`}>
            <span className="eyebrow">Recommended action</span>
            <h4>{workspace.customerDecision?.recommendation?.action || "No recommendation yet"}</h4>
            <p>{workspace.customerDecision?.recommendation?.reason || "Decision support appears here."}</p>
            <small>{workspace.customerDecision?.summary || "Select a customer to generate a summary."}</small>
          </div>
        </div>
      </Panel>

      <Panel title="Add customer" description="Create new CRM records.">
        <form className="form-stack" onSubmit={workspace.handleCustomerSubmit}>
          <label className="field">
            <span>Name</span>
            <input
              value={workspace.customerForm.name}
              onChange={(event) =>
                workspace.setCustomerForm({ ...workspace.customerForm, name: event.target.value })
              }
              placeholder="Mika Reyes"
              required
            />
          </label>

          <label className="field">
            <span>Email</span>
            <input
              type="email"
              value={workspace.customerForm.email}
              onChange={(event) =>
                workspace.setCustomerForm({ ...workspace.customerForm, email: event.target.value })
              }
              placeholder="mika@company.com"
              required
            />
          </label>

          <div className="compact-grid">
            <label className="field">
              <span>Segment</span>
              <select
                value={workspace.customerForm.segment}
                onChange={(event) =>
                  workspace.setCustomerForm({ ...workspace.customerForm, segment: event.target.value })
                }
              >
                <option value="growth">Growth</option>
                <option value="vip">VIP</option>
                <option value="at-risk">At risk</option>
                <option value="standard">Standard</option>
              </select>
            </label>

            <label className="field">
              <span>Status</span>
              <select
                value={workspace.customerForm.status}
                onChange={(event) =>
                  workspace.setCustomerForm({ ...workspace.customerForm, status: event.target.value })
                }
              >
                <option value="active">Active</option>
                <option value="prospect">Prospect</option>
                <option value="paused">Paused</option>
              </select>
            </label>
          </div>

          <button type="submit" disabled={workspace.isBusy}>
            <Users size={16} />
            <span>Save customer</span>
          </button>
        </form>
      </Panel>

      <Panel title="Record order" description="Capture demand and refresh customer context.">
        <form className="form-stack" onSubmit={workspace.handleOrderSubmit}>
          <label className="field">
            <span>Customer</span>
            <select
              value={workspace.orderForm.customer_id}
              onChange={(event) =>
                workspace.setOrderForm({ ...workspace.orderForm, customer_id: event.target.value })
              }
              required
            >
              <option value="">Select customer</option>
              {workspace.customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.name}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            <span>Order items</span>
            <textarea
              value={workspace.orderForm.items}
              onChange={(event) =>
                workspace.setOrderForm({ ...workspace.orderForm, items: event.target.value })
              }
              placeholder="Starter bundle, refill pack"
              rows={4}
              required
            />
          </label>

          <div className="compact-grid">
            <label className="field">
              <span>Total</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={workspace.orderForm.total}
                onChange={(event) =>
                  workspace.setOrderForm({ ...workspace.orderForm, total: event.target.value })
                }
                placeholder="129.50"
                required
              />
            </label>

            <label className="field">
              <span>Status</span>
              <select
                value={workspace.orderForm.status}
                onChange={(event) =>
                  workspace.setOrderForm({ ...workspace.orderForm, status: event.target.value })
                }
              >
                <option value="completed">Completed</option>
                <option value="processing">Processing</option>
                <option value="pending">Pending</option>
              </select>
            </label>
          </div>

          <button type="submit" disabled={workspace.isBusy}>
            <ArrowRight size={16} />
            <span>Save order</span>
          </button>
        </form>
      </Panel>

      <Panel
        title="Selected customer orders"
        description="Recent order history for the current customer focus."
        className="panel--span-2"
      >
        <div className="stack-list">
          {workspace.selectedCustomerOrders.length === 0 ? (
            <p className="empty-copy">No orders have been recorded for this customer yet.</p>
          ) : (
            workspace.selectedCustomerOrders.slice(0, 8).map((order) => (
              <div key={order.id} className="list-row">
                <div>
                  <strong>{formatCurrency(order.total)}</strong>
                  <p>{compactList(order.items)}</p>
                </div>
                <small>{formatDateTime(order.placed_at)}</small>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}

function CatalogPage({ workspace }) {
  const syncTone = getTone(workspace.agentResult?.sync_status?.status);

  return (
    <div className="page-grid page-grid--catalog">
      <Panel title="Onboard product" description="Create a product and trigger the AI-assisted workflow.">
        <form className="form-stack" onSubmit={workspace.handleProductSubmit}>
          <label className="field">
            <span>Name</span>
            <input
              value={workspace.productForm.name}
              onChange={(event) =>
                workspace.setProductForm({ ...workspace.productForm, name: event.target.value })
              }
              placeholder="Orbit Task Lamp"
              required
            />
          </label>

          <div className="compact-grid">
            <label className="field">
              <span>SKU</span>
              <input
                value={workspace.productForm.sku}
                onChange={(event) =>
                  workspace.setProductForm({ ...workspace.productForm, sku: event.target.value })
                }
                placeholder="ORBIT-001"
                required
              />
            </label>

            <label className="field">
              <span>Price</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={workspace.productForm.price}
                onChange={(event) =>
                  workspace.setProductForm({ ...workspace.productForm, price: event.target.value })
                }
                placeholder="49.99"
                required
              />
            </label>
          </div>

          <label className="field">
            <span>Category</span>
            <input
              value={workspace.productForm.category}
              onChange={(event) =>
                workspace.setProductForm({ ...workspace.productForm, category: event.target.value })
              }
              placeholder="Leave blank for AI selection"
            />
          </label>

          <label className="field">
            <span>Description</span>
            <textarea
              value={workspace.productForm.description}
              onChange={(event) =>
                workspace.setProductForm({ ...workspace.productForm, description: event.target.value })
              }
              placeholder="Leave blank for generated copy"
              rows={5}
            />
          </label>

          <label className="field">
            <span>Tags</span>
            <input
              value={workspace.productForm.tags}
              onChange={(event) =>
                workspace.setProductForm({ ...workspace.productForm, tags: event.target.value })
              }
              placeholder="desk, lighting, focus"
            />
          </label>

          <label className="field">
            <span>Attributes</span>
            <textarea
              value={workspace.productForm.attributes}
              onChange={(event) =>
                workspace.setProductForm({ ...workspace.productForm, attributes: event.target.value })
              }
              placeholder={"finish: matte black\nbrightness: 900 lumens"}
              rows={4}
            />
          </label>

          <label className="toggle-field">
            <input
              type="checkbox"
              checked={workspace.productForm.sync_to_woocommerce}
              onChange={(event) =>
                workspace.setProductForm({
                  ...workspace.productForm,
                  sync_to_woocommerce: event.target.checked,
                })
              }
            />
            <span>Sync to WooCommerce after the workflow completes</span>
          </label>

          <button type="submit" disabled={workspace.isBusy}>
            <PackagePlus size={16} />
            <span>Run onboarding</span>
          </button>
        </form>
      </Panel>

      <Panel title="Latest workflow" description="See the last AI-driven product run and sync result.">
        {!workspace.agentResult ? (
          <p className="empty-copy">The most recent automation run will appear here.</p>
        ) : (
          <div className="detail-stack">
            <div className="info-row">
              <span>Product</span>
              <strong>{workspace.agentResult.product.name}</strong>
            </div>
            <div className="info-row">
              <span>Price</span>
              <strong>{formatCurrency(workspace.agentResult.product.price)}</strong>
            </div>
            <div className="info-row">
              <span>WooCommerce sync</span>
              <StatusBadge label={workspace.agentResult.sync_status.status} tone={syncTone} />
            </div>
            <div className="step-list">
              {workspace.agentResult.steps.map((step) => (
                <div key={step} className="step-row">
                  <ArrowRight size={14} />
                  <span>{step}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </Panel>

      <Panel
        title="Product directory"
        description="Filter the live catalog without burying it beneath onboarding controls."
        className="panel--span-2"
        actions={
          <label className="field field--inline">
            <span>Filter</span>
            <input
              value={workspace.catalogFilter}
              onChange={(event) => workspace.setCatalogFilter(event.target.value)}
              placeholder="Name, SKU, category, or tag"
            />
          </label>
        }
      >
        <div className="table-list">
          <div className="table-head">
            <span>Product</span>
            <span>Category</span>
            <span>Tags</span>
            <span>Price</span>
          </div>

          {workspace.visibleProducts.length === 0 ? (
            <p className="empty-copy">No products match the current filter.</p>
          ) : (
            workspace.visibleProducts.map((product) => (
              <div key={product.id} className="table-row">
                <div>
                  <strong>{product.name}</strong>
                  <p>SKU {product.sku}</p>
                </div>
                <span>{product.category || "General"}</span>
                <span>{compactList(product.tags || [])}</span>
                <strong>{formatCurrency(product.price)}</strong>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}

function SearchPage({ workspace }) {
  return (
    <div className="page-grid page-grid--search">
      <Panel
        title="Semantic search"
        description="Run similarity search in its own workspace, separate from product creation."
        className="panel--span-2"
      >
        <form className="search-form" onSubmit={workspace.handleSearch}>
          <label className="field field--grow">
            <span>Search query</span>
            <input
              value={workspace.searchQuery}
              onChange={(event) => workspace.setSearchQuery(event.target.value)}
              placeholder="wireless audio for long focus sessions"
            />
          </label>

          <button type="submit" disabled={workspace.isBusy}>
            <Search size={16} />
            <span>Run search</span>
          </button>
        </form>

        <div className="shortcut-list shortcut-list--row">
          {searchPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="shortcut-button"
              onClick={() => workspace.runSearch(prompt)}
              disabled={workspace.isBusy}
            >
              <Search size={15} />
              <span>{prompt}</span>
            </button>
          ))}
        </div>
      </Panel>

      <Panel
        title="Search results"
        description="Similarity scores and product matches from the indexed catalog."
        className="panel--span-2"
      >
        <div className="table-list">
          <div className="table-head table-head--search">
            <span>Product</span>
            <span>Category</span>
            <span>SKU</span>
            <span>Match</span>
          </div>

          {workspace.searchResults.length === 0 ? (
            <p className="empty-copy">Run a search to inspect similarity scores across the catalog.</p>
          ) : (
            workspace.searchResults.map((result) => (
              <div key={result.product_id} className="table-row table-row--search">
                <div>
                  <strong>{result.metadata.name}</strong>
                  <p>{result.metadata.description || "No description available"}</p>
                </div>
                <span>{result.metadata.category || "Uncategorized"}</span>
                <span>{result.metadata.sku}</span>
                <strong>{Math.round(result.score * 100)}%</strong>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}

export default function App() {
  const workspace = useWorkspaceData();

  return (
    <AppShell workspace={workspace}>
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<OverviewPage workspace={workspace} />} />
        <Route path="/assistant" element={<AssistantPage workspace={workspace} />} />
        <Route path="/crm" element={<CrmPage workspace={workspace} />} />
        <Route path="/catalog" element={<CatalogPage workspace={workspace} />} />
        <Route path="/search" element={<SearchPage workspace={workspace} />} />
      </Routes>
    </AppShell>
  );
}
