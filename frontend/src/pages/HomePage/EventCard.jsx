import { Link } from "react-router-dom";
import EventImage from "../../components/events/EventImage";
import { categoryLabel } from "../../components/events/eventFields";
import { formatDateTime, salesState } from "../../utils/eventPresentation";

const TONES = {
    success: "bg-emerald-600 text-white",
    info: "bg-sky-600 text-white",
    warning: "bg-amber-500 text-white",
    muted: "bg-slate-600 text-white",
    danger: "bg-red-600 text-white",
};

export default function EventCard({ event, index = 0 }) {
    const eventId = event.eventId || event.id;
    const state = salesState(event);
    return (
        <article className="bg-white rounded-2xl overflow-hidden border border-slate-100 shadow-sm hover:shadow-md transition-shadow flex flex-col group focus-within:ring-2 focus-within:ring-[#4353ff]" data-testid="event-card">
            <Link to={`/event/${eventId}`} tabIndex={-1} aria-hidden="true" className="relative aspect-video w-full overflow-hidden bg-slate-100 block">
                <EventImage bannerUrl={event.bannerUrl} alt="" variant="thumbnail" eager={index < 4}
                    sizes="(min-width:1024px) 25vw, (min-width:640px) 50vw, 100vw"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" />
                <span className={`absolute top-3 left-3 text-xs font-semibold px-3 py-1 rounded-full shadow-sm ${TONES[state.tone]}`}>{state.label}</span>
            </Link>
            <div className="p-5 flex-1 flex flex-col justify-between gap-4">
                <div className="space-y-2.5">
                    <p className="text-xs font-semibold uppercase tracking-wide text-[#4353ff]">{categoryLabel(event.category)}</p>
                    <h3 className="font-bold text-slate-900 text-base leading-snug line-clamp-2 min-h-[2.75rem]">
                        <Link to={`/event/${eventId}`} className="hover:text-[#4353ff] focus:outline-none after:absolute after:inset-0 after:content-['']">{event.name}</Link>
                    </h3>
                    <div className="space-y-1.5 text-sm text-slate-600">
                        <p className="line-clamp-1"><span className="sr-only">Địa điểm: </span>📍 {event.venue || "Chưa cập nhật địa điểm"}</p>
                        {event.startsAt && <p><span className="sr-only">Thời gian: </span>🗓 <time dateTime={event.startsAt}>{formatDateTime(event.startsAt)}</time></p>}
                    </div>
                </div>
            </div>
        </article>
    );
}
