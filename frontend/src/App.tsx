import React, { useEffect, useState } from "react";
import { api } from "./api/client";
import { TopNavbar, pageLabels, type NavPage } from "./components/TopNavbar";
import { DashboardPage } from "./pages/DashboardPage";
import { UploadPage } from "./pages/UploadPage";
import { AgentExecutionPage } from "./pages/AgentExecutionPage";
import { VerificationResultPage } from "./pages/VerificationResultPage";
import { ReviewCenterPage } from "./pages/ReviewCenterPage";
import { PurchaseOrdersPage } from "./pages/PurchaseOrdersPage";
import { HistoryPage } from "./pages/HistoryPage";
import { EvaluationPage } from "./pages/EvaluationPage";

interface Route {
  page: NavPage;
  invoiceId: number | null;
}

function readRoute(): Route {
  const [page, id] = window.location.hash.slice(1).split("/");
  const invoiceId = id && /^\d+$/.test(id) ? Number(id) : 0;
  return {
    page: Object.prototype.hasOwnProperty.call(pageLabels, page) ? page as NavPage : "dashboard",
    invoiceId: Number.isSafeInteger(invoiceId) && invoiceId > 0 ? invoiceId : null,
  };
}

export function App() {
  const [route, setRoute] = useState(readRoute);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<number | null>(route.invoiceId);
  const [pendingReviewsCount, setPendingReviewsCount] = useState(0);
  const [extractionMode, setExtractionMode] = useState<string | null>(null);

  const refreshCounts = () => {
    api.getDashboardStats().then((s) => setPendingReviewsCount(s.pending_reviews_count)).catch(() => {});
  };

  const navigate = (page: NavPage, invoiceId: number | null = null) => {
    const hash = `#${page}${invoiceId ? `/${invoiceId}` : ""}`;
    if (window.location.hash !== hash) {
      window.history.pushState(null, "", hash);
    }
    setRoute({ page, invoiceId });
    if (invoiceId !== null) setSelectedInvoiceId(invoiceId);
  };

  useEffect(() => {
    const sync = () => {
      const current = readRoute();
      setRoute(current);
      if (current.invoiceId !== null) setSelectedInvoiceId(current.invoiceId);
    };
    window.addEventListener("popstate", sync);
    window.addEventListener("hashchange", sync);
    return () => {
      window.removeEventListener("popstate", sync);
      window.removeEventListener("hashchange", sync);
    };
  }, []);

  useEffect(() => {
    api.getHealth().then((h) => setExtractionMode(h.extraction_mode)).catch(() => setExtractionMode(null));
    refreshCounts();
  }, [route.page]);

  useEffect(() => {
    window.scrollTo(0, 0);
    document.title = `${pageLabels[route.page]} | InvoiceGuard AI`;
  }, [route.page, route.invoiceId]);

  const selectInvoice = (id: number, page: NavPage = "results") => navigate(page, id);
  const activePage = route.page;

  return (
    <div className="min-h-screen lg:pl-56">
      <a href="#main-content" onClick={(event) => {
        event.preventDefault();
        document.getElementById("main-content")?.focus();
      }} className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:p-3">
        Skip to content
      </a>
      <TopNavbar
        activePage={activePage}
        onNavigate={(page) => navigate(page, page === "agent" || page === "results" ? selectedInvoiceId : null)}
        pendingReviewsCount={pendingReviewsCount}
        extractionMode={extractionMode}
      />
      <main id="main-content" tabIndex={-1} className="workspace-width min-h-[calc(100vh-4rem)] py-6 sm:py-8">
        {activePage === "dashboard" && (
          <DashboardPage onNavigate={navigate} onSelectInvoice={selectInvoice} />
        )}
        {activePage === "upload" && <UploadPage onStartedExecution={(id) => selectInvoice(id, "agent")} />}
        {activePage === "agent" && (
          <AgentExecutionPage
            invoiceId={route.invoiceId}
            onSelectInvoice={(id) => selectInvoice(id, "agent")}
            onViewResults={selectInvoice}
          />
        )}
        {activePage === "results" && (
          <VerificationResultPage
            invoiceId={route.invoiceId}
            onViewAgentTrace={(id) => selectInvoice(id, "agent")}
            onGoToReviews={() => navigate("reviews", route.invoiceId)}
            onGoToHistory={() => navigate("history")}
          />
        )}
        {activePage === "reviews" && (
          <ReviewCenterPage
            key={route.invoiceId ?? "queue"}
            preferredInvoiceId={route.invoiceId}
            onViewResults={selectInvoice}
            onResolved={refreshCounts}
          />
        )}
        {activePage === "pos" && <PurchaseOrdersPage />}
        {activePage === "history" && <HistoryPage onSelectInvoice={selectInvoice} />}
        {activePage === "evaluation" && <EvaluationPage />}
      </main>
    </div>
  );
}

export default App;
