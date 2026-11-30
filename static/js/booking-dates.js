/* Booking-bar date pickers (flatpickr).
 *
 * Every form with a check-in / check-out pair gets two linked calendars:
 * check-out can never be before check-in + 1 night, past dates cannot
 * be picked, and the value posted is always YYYY-MM-DD — the same
 * format the native date fields posted before, so the server code is
 * unchanged. disableMobile forces the styled calendar on phones too,
 * instead of each phone's own native picker.
 */
(function () {
    function addDays(d, n) {
        var c = new Date(d.getTime());
        c.setDate(c.getDate() + n);
        return c;
    }

    function parseYMD(s) {
        if (!s) return null;
        var p = s.split("-");
        if (p.length !== 3) return null;
        var d = new Date(+p[0], +p[1] - 1, +p[2]);
        return isNaN(d.getTime()) ? null : d;
    }

    function initForm(form) {
        var checkIn = form.querySelector('input[name="start_date"].js-date-picker');
        var checkOut = form.querySelector('input[name="end_date"].js-date-picker');
        if (!checkIn || !checkOut || typeof flatpickr === "undefined") return;

        var today = new Date();
        today.setHours(0, 0, 0, 0);
        var outPicker;

        var inPicker = flatpickr(checkIn, {
            dateFormat: "Y-m-d",
            minDate: today,
            disableMobile: true,
            onChange: function (dates) {
                if (!dates[0] || !outPicker) return;
                var minOut = addDays(dates[0], 1);
                outPicker.set("minDate", minOut);
                var outDate = outPicker.selectedDates[0];
                if (!outDate || outDate <= dates[0]) {
                    outPicker.setDate(minOut, true);
                }
            },
        });

        outPicker = flatpickr(checkOut, {
            dateFormat: "Y-m-d",
            minDate: addDays(parseYMD(checkIn.value) || today, 1),
            disableMobile: true,
            onChange: function (dates) {
                if (!dates[0]) return;
                inPicker.set("maxDate", addDays(dates[0], -1));
            },
        });

        var outDate = parseYMD(checkOut.value);
        if (outDate) inPicker.set("maxDate", addDays(outDate, -1));
    }

    document.querySelectorAll("form").forEach(initForm);
})();
