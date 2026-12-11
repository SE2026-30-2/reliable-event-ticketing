import { useState, useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import Header from "../../components/layout/Header";
import Footer from "../../components/layout/Footer";
import EventCard from "./EventCard.jsx"
import { eventService } from "../../services/eventService";
import EventImage from "../../components/events/EventImage";
import { categories } from "../../components/events/eventFields";

const DEFAULT_PAGE_SIZE = 12;
const MAX_PAGE_SIZE = 48;
const VALID_CATEGORIES = new Set(categories.map(([id]) => id));
const positiveInt = (value, fallback, max = Number.MAX_SAFE_INTEGER) => {
  const n = Number(value);
  return /^\d+$/.test(String(value ?? "")) && n >= 1 ? Math.min(n, max) : fallback;
};

export default function Home() {
  const [events, setEvents] = useState([]);
  // The URL is the single source of truth for q / category / page / size, so refresh, back/forward and shared links work.
  const [params, setParams] = useSearchParams();
  const searchTerm = (params.get("q") || "").trim().slice(0, 100);
  const rawCategory = params.get("category") || "";
  const selectedCategory = VALID_CATEGORIES.has(rawCategory) ? rawCategory : "ALL";
  const pageSize = positiveInt(params.get("size"), DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE);
  const page = positiveInt(params.get("page"), 1) - 1; // URL pages are 1-based, the API is 0-based
  // Input draft re-syncs whenever the URL term changes (back/forward, shared link) without an effect.
  const [draft, setDraft] = useState({ for: searchTerm, text: searchTerm });
  if (draft.for !== searchTerm) setDraft({ for: searchTerm, text: searchTerm });
  const searchQuery = draft.text;
  const setSearchQuery = (text) => setDraft({ for: searchTerm, text });
  const updateParams = (changes, { resetPage = false, replace = false } = {}) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value === "" || value === null || value === undefined || (key === "page" && Number(value) <= 1) || (key === "category" && value === "ALL")) next.delete(key);
      else next.set(key, String(value));
    }
    if (resetPage) next.delete("page");
    setParams(next, { replace });
  };
  const [pageInfo, setPageInfo] = useState({ totalElements: 0, totalPages: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [retry, setRetry] = useState(0);
  const listTop = useRef(null);

  useEffect(() => {
    let cancelled = false;
    async function fetchEvents() {
      try {
        setLoading(true);
        setError(null);
        // Server-side search, category filter and pagination; the API returns only published, not-yet-ended events.
        const data = await eventService.getEvents(searchTerm, page, pageSize, selectedCategory === "ALL" ? undefined : selectedCategory);
        if (cancelled) return;
        setEvents(data?.content || []);
        setPageInfo({ totalElements: data?.totalElements ?? 0, totalPages: data?.totalPages ?? 0 });
      } catch (err) {
        if (cancelled) return;
        console.error("Lỗi khi tải danh sách sự kiện:", err);
        setError("Không thể tải danh sách sự kiện. Vui lòng thử lại sau.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchEvents();
    return () => { cancelled = true; };
  }, [searchTerm, selectedCategory, page, pageSize, retry]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    updateParams({ q: searchQuery.trim().slice(0, 100) }, { resetPage: true });
  };
  const chooseCategory = (id) => updateParams({ category: id }, { resetPage: true });
  const goToPage = (next) => { updateParams({ page: next + 1 }); listTop.current?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  // A shared URL can point past the last page: fall back to the last real page instead of showing an empty list.
  useEffect(() => {
    if (!loading && !error && pageInfo.totalPages > 0 && page >= pageInfo.totalPages) updateParams({ page: pageInfo.totalPages }, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, error, pageInfo.totalPages, page]);
  const visibleEvents = events;
  const heroEvent = !searchTerm && selectedCategory === "ALL" && page === 0 ? events.find((event) => event.bannerUrl) : null;

  return (
      <div className="bg-[#f8fafc] text-slate-800 font-sans antialiased min-h-screen flex flex-col justify-between">
        <Header />

        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-10 flex-1 w-full">
          {/* Hero Section */}
          <section className="relative rounded-3xl overflow-hidden bg-gradient-to-br from-[#eef4ff] via-[#f4f6fe] to-[#e9edff] border border-indigo-50/70 p-8 sm:p-12 lg:p-14 shadow-sm">
            <div className="absolute left-8 bottom-1/3 opacity-70 text-[#4353ff]">
              <svg className="w-7 h-7 fill-current" viewBox="0 0 24 24">
                <path d="M12 0l2.5 8.5L23 11l-8.5 2.5L12 22l-2.5-8.5L1 11l8.5-2.5z"></path>
              </svg>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center relative z-10">
              <div className="lg:col-span-7 space-y-6">
                <div className="inline-flex items-center space-x-2 text-xs uppercase tracking-widest font-bold text-slate-500">
                  <span>Khám phá</span>
                  <span className="text-slate-300">•</span>
                  <span>Trải nghiệm</span>
                  <span className="text-slate-300">•</span>
                  <span>Kết nối</span>
                </div>
                <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-extrabold text-slate-900 leading-[1.25] tracking-tight">
                  Những sự kiện <span className="text-[#3b49df]">tuyệt vời</span>
                  <br />
                  đang chờ bạn!
                </h1>
                <p className="text-base sm:text-lg text-slate-600 max-w-xl font-normal leading-relaxed">
                  Từ âm nhạc, thể thao, hội thảo đến các sự kiện giải trí, đừng bỏ
                  lỡ những khoảnh khắc đáng nhớ nhất!
                </p>

                <div className="pt-2">
                  <form
                      onSubmit={handleSearchSubmit}
                      className="bg-white rounded-full p-2 pl-5 shadow-lg shadow-indigo-100/50 border border-slate-200/80 flex items-center justify-between max-w-xl transition-all focus-within:ring-2 focus-within:ring-[#4353ff] focus-within:border-transparent"
                  >
                    <div className="flex items-center flex-1 space-x-3 overflow-hidden pr-2">
                      <svg
                          className="w-5 h-5 text-slate-400 flex-shrink-0"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                      >
                        <path
                            d="M21 21l-4.35-4.35m1.85-5.15a7 7 0 11-14 0 7 7 0 0114 0z"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth="2"
                        ></path>
                      </svg>
                      <input
                          className="w-full border-none focus:ring-0 text-sm text-slate-700 placeholder-slate-400 p-0 font-normal outline-none"
                          placeholder="Tìm kiếm sự kiện theo tên hoặc địa điểm..."
                          type="text"
                          value={searchQuery}
                          onChange={(e) => setSearchQuery(e.target.value)}
                      />
                    </div>
                    <button
                        className="bg-[#4353ff] hover:bg-[#3745dc] text-white px-6 py-3 rounded-full text-sm font-semibold flex items-center space-x-2 transition-all flex-shrink-0 shadow-md shadow-indigo-200"
                        type="submit"
                    >
                      <span>Tìm kiếm</span>
                      <svg
                          className="w-4 h-4 stroke-[2.5]"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                      >
                        <path
                            d="M14 5l7 7m0 0l-7 7m7-7H3"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                        ></path>
                      </svg>
                    </button>
                  </form>
                </div>
              </div>

              <div className="lg:col-span-5 relative flex justify-center items-center">
                <div className="absolute -right-2 top-4 transform rotate-12 text-[#4353ff] font-['Caveat'] text-2xl select-none z-20 hidden sm:block">
                  <span className="block font-bold">Good Vibes</span>
                  <span className="block -mt-1 font-bold">
                  Only <span className="text-xl">♡</span>
                </span>
                </div>
                <div className="relative w-full max-w-[460px] aspect-[4/3] rounded-[40px] overflow-hidden shadow-2xl border-4 border-white/80 transform rotate-1 hover:rotate-0 transition-transform duration-500">
                  <EventImage bannerUrl={heroEvent?.bannerUrl} variant="banner" eager alt={heroEvent ? `Sự kiện sắp diễn ra: ${heroEvent.name}` : ""} className="w-full h-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-[#201047]/60 via-transparent to-transparent"></div>
                </div>
              </div>
            </div>
          </section>

          {/* Categories Section */}
          <section className="space-y-6" id="events" ref={listTop}>
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="flex items-center space-x-3">
                <div className="w-1.5 h-6 bg-[#4353ff] rounded-full"></div>
                <h2 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
                  {searchTerm
                      ? `Kết quả tìm kiếm cho: "${searchTerm}"`
                      : "Sự kiện sắp diễn ra"}
                </h2>
              </div>
            </div>

            <div className="flex items-center gap-2.5 overflow-x-auto pb-2 scrollbar-none text-sm font-semibold" role="group" aria-label="Lọc theo danh mục">
              {[["ALL", "Tất cả"], ...categories].map(([id, label]) => (
                <button key={id} type="button" aria-pressed={selectedCategory === id} onClick={() => chooseCategory(id)}
                  className={`px-5 py-2.5 rounded-full transition-all flex-shrink-0 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#4353ff] ${selectedCategory === id ? "bg-[#4353ff] text-white shadow-sm shadow-indigo-200" : "bg-white hover:bg-slate-100 text-slate-700 border border-slate-200/80"}`}>
                  {label}
                </button>
              ))}
            </div>
          </section>

          {/* Danh sách sự kiện dùng EventCard */}
          <section className="pb-12">
            {loading ? (
                <div className="flex justify-center items-center py-20">
                  <div className="text-indigo-600 font-semibold text-base animate-pulse">
                    Đang tải danh sách sự kiện...
                  </div>
                </div>
            ) : error ? (
                <div role="alert" className="bg-red-50 text-red-600 p-4 rounded-2xl text-center text-sm font-medium space-y-3">
                  <p>{error}</p>
                  <button type="button" onClick={() => setRetry((n) => n + 1)} className="px-4 py-2 rounded-lg bg-white border border-red-200 font-semibold">Thử lại</button>
                </div>
            ) : visibleEvents.length === 0 ? (
                <div className="bg-white rounded-3xl p-12 text-center border border-slate-100 shadow-sm">
                  <p className="text-slate-500 font-medium">
                    Không tìm thấy sự kiện nào phù hợp.
                  </p>
                </div>
            ) : (
                <>
                  <p className="text-sm text-slate-500 mb-4" role="status">{pageInfo.totalElements} sự kiện{searchTerm ? ` phù hợp với "${searchTerm}"` : ""}</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                    {visibleEvents.map((event, index) => (
                        <div key={event.eventId || event.id} className="relative"><EventCard event={event} index={index} /></div>
                    ))}
                  </div>
                  {pageInfo.totalPages > 1 && (
                    <nav className="flex items-center justify-center gap-3 mt-8" aria-label="Phân trang sự kiện">
                      <button type="button" disabled={page === 0} onClick={() => goToPage(page - 1)} className="px-4 py-2 rounded-lg border border-slate-200 bg-white text-sm font-semibold disabled:opacity-40">Trang trước</button>
                      <span className="text-sm text-slate-600" aria-live="polite">Trang {page + 1} / {pageInfo.totalPages}</span>
                      <button type="button" disabled={page + 1 >= pageInfo.totalPages} onClick={() => goToPage(page + 1)} className="px-4 py-2 rounded-lg border border-slate-200 bg-white text-sm font-semibold disabled:opacity-40">Trang sau</button>
                    </nav>
                  )}
                </>
            )}
          </section>
        </main>

        <Footer />
      </div>
  );
}
