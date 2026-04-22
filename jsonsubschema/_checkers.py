'''
Created on June 24, 2019
@author: Andrew Habib
'''

import copy
import json
import math
import sys

import portion as I
from greenery import parse

import jsonsubschema.config as config

import jsonsubschema._constants as definitions
import jsonsubschema._utils as utils
from jsonsubschema._utils import print_db
from jsonsubschema.exceptions import (
    UnsupportedNegatedArray,
    UnsupportedNegatedObject
)


class UninhabitedMeta(type):

    def __call__(cls, *args, **kwargs):
        obj = type.__call__(cls, *args, **kwargs)
        obj.updateInternalState()
        obj.isUninhabited()
        utils.validate_schema(obj)
        return obj


class JSONschema(dict, metaclass=UninhabitedMeta):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Since one might call the below constructor directly
        # with a jsonschema as the constructor parameter,
        # we also validate that the actual parameter after
        # being build into a normal dict, is a valid schema.
        utils.validate_schema(self)

        # Instead of adding enum at every child constructor,
        # do it here once and fir all.
        if "enum" in self:
            self.enum = self["enum"]

    def updateInternalState(self):
        pass

    def isBoolean(self):
        return self.keys() & definitions.Jconnectors

    def hasEnum(self):
        return "enum" in self.keys() or hasattr(self, "enum")

    def isUninhabited(self):
        # Don't store uninhabited key,
        # but rather re-check on the fly to
        # get an updated results based on the
        # current internal state.
        uninhabited = self._isUninhabited()  # and (
        # "enum" in self and not self["enum"])
        if config.WARN_UNINHABITED and uninhabited:
            print("Found an uninhabited type at: ", type(self), self)
        return uninhabited

    def meet(self, s):
        #
        # if self == s or is_top(s):
        pass

    # @staticmethod
    # def meet_enum(s1, s2):
        # enum = set(s1.get("enum", [])) | set(s2.get("enum", []))
        # valid_enum1 = utils.get_valid_enum_vals(enum, s1)
        # valid_enum2 = utils.get_valid_enum_vals(enum, s2)
        # return set(valid_enum1) & set(valid_enum2)
        # return list(valid_enum1) + list(valid_enum2)

    def meet_handle_rhs(self, s, meet_cb):

        pass

    def _join(self, s):
        ''' Place holder in case a subclass does not implement its own join.
            Should be removed once we are done fully implementing join '''
        ret = {"anyOf": [self, s]}
        # print("Eww! Using abstract _join :: running into corner case!")
        return JSONanyOf(ret)

    def join(self, s):
        #
        # if self == s or is_bot(s):
        if is_bot(s):
            return self
        #
        if is_bot(self):
            return s
        #
        if is_top(self) or is_top(s):
            return JSONtop()
        #
        ret = self._join(s)
        #
        if self.hasEnum() and s.hasEnum():
            enum = JSONschema.join_enum(self, s)
            if enum:
                ret.enum = ret["enum"] = list(enum)
        # instead of returning uninhabited types, return bot
        if is_bot(ret):
            return JSONbot()
        else:
            return ret

    @staticmethod
    def join_enum(s1, s2):
        if s1.type == s2.type:
            try:
                return sorted(set(s1.enum) | set(s2.enum))
            except:
                return s1.enum + s2.enum

    def isSubtype(self, s):
        #
        # if self == s or is_bot(self) or is_top(s):
        if is_bot(self) or is_top(s):
            return True
        #
        if (not is_bot(self) and is_bot(s)) \
                or (is_top(self) and not is_top(s)):
            return False
        #
        return self.subtype_enum(s) and self._isSubtype(s)

    def isSubtype_nonTrivial(self, s):
        return self._isSubtype_nonTrivial(s)

    def subtype_enum(self, s):
        if self.hasEnum():
            valid_enum = utils.get_valid_enum_vals(self.enum, s)
            # no need to check individual elements
            # as enum values are unique by definition
            if len(valid_enum) == len(self.enum):
                return True
            else:
                return False
        else:
            return True

    def isSubtype_handle_rhs(self, s, isSubtype_cb):

        if s.isBoolean():
            if s.type == "anyOf":
                if not s.nonTrivialJoin:
                    return any(isSubtype_cb(self, i) for i in s.anyOf)
                else:
                    return self.isSubtype_nonTrivial(s)

            # elif s.type == "allOf":
            #     return all(isSubtype_cb(self, i) for i in s.allOf)
            # elif s.type == "oneOf":
            #     return utils.one(isSubtype_cb(self, i) for i in s.oneOf)
            # elif s.type == "not":
            #     # TODO
            #     print("No handling of 'not' on rhs yet.")
            #     return None
        # else:
        return isSubtype_cb(self, s)


class JSONtop(JSONschema):
    def __init__(self):
        super().__init__({})
        self.type = "top"

    def _isUninhabited(self):
        return False

    def _meet(self, s):
        pass

    def _join(self, s):
        return self

    def _isSubtype(self, s):

        def _isTopSubtype(s1, s2):
            pass

        super().isSubtype_handle_rhs(s, _isTopSubtype)

    def __eq__(self, s):
        if is_top(s):
            return True
        else:
            return False

    def __repr__(self):
        return "JSON_TOP"

    def __bool__(self):
        return True


def is_top(obj):
    return obj is True or obj == {} or isinstance(obj, JSONtop)


class JSONbot(JSONschema):
    def __init__(self):
        super().__init__({"not": {}})
        self.type = "bot"

    def _isUninhabited(self):
        return True

    def _meet(self, s):
        pass

    def _join(self, s):
        return s

    def _isSubtype(self, s):

        def _isBotSubtype(s1, s2):
            pass

        super().isSubtype_handle_rhs(s, _isBotSubtype)

    def __eq__(self, s):
        if is_bot(s):
            return True
        else:
            return False

    def __repr__(self):
        return "JSON_BOT"

    def __bool__(self):
        return False


def is_bot(obj):
    return obj is False \
        or (utils.is_dict(obj) and obj.get("not") == {}) \
        or isinstance(obj, JSONbot) \
        or (isinstance(obj, JSONschema) and obj.isUninhabited())


class JSONTypeString(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "string"
        self.minLength = self.get("minLength", 0)
        self.maxLength = self.get("maxLength", I.inf)
        # json regexes are not anchored but the greenery library we use
        # for regex inclusion assumes anchored regexes. So
        # pad the regex with '.*' from both sides.
        if "pattern" in s:
            patrn = utils.regex_unanchor(s["pattern"])
            self.pattern = utils.prepare_pattern_for_greenry(patrn)
        else:
            self.pattern = ""

    def _isUninhabited(self):
        return (self.minLength > self.maxLength)
        # or self.pattern == None
        # See comment below at updateInternalState()
        # or self.range_with_pattern == None

    def updateInternalState(self):
        pass
        #
        # Should be done here to check for uninhabited string schema
        # But will defer it to the actual subtype check for performance...
        # range = utils.string_range_to_regex(self.minLength, self.maxLength)
        # self.range_with_pattern = utils.regex_meet(range, self.pattern)

    def _meet(self, s):

        pass

    def _join(self, s):

        def _joinString(s1, s2):
            if s2.type == "string":
                ret = {}
                mn = min(s1.minLength, s2.minLength)
                if utils.is_num(mn):
                    ret["minLength"] = mn
                mx = max(s1.maxLength, s2.maxLength)
                if utils.is_num(mx):
                    ret["maxLength"] = mx
                if s1.minLength == 0 and s1.maxLength == I.inf:
                    s1_range = None
                else:
                    s1_range = utils.string_range_to_regex(
                        s1.minLength, s1.maxLength)
                if s2.minLength == 0 and s2.maxLength == I.inf:
                    s2_range = None
                else:
                    s2_range = utils.string_range_to_regex(
                        s2.minLength, s2.maxLength)
                s1_new_pattern = utils.regex_meet(s1_range, s1.pattern)
                s2_new_pattern = utils.regex_meet(s2_range, s2.pattern)
                if s1_new_pattern and s2_new_pattern:
                    ret["pattern"] = "^" + s1_new_pattern + \
                        "$|^" + s2_new_pattern + "$"
                return JSONTypeString(ret)
            else:
                return JSONanyOf({"anyOf": [s1, s2]})

        return _joinString(self, s)

    def _isSubtype(self, s):

        def _isStringSubtype(s1, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isStringSubtype)

    @staticmethod
    def neg(s):
        negated_strings = []
        non_string = boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("string")})

        if "minLength" in s and s["minLength"] - 1 >= 0:
            negated_strings.append(JSONTypeString(
                {"maxLength": s["minLength"] - 1}))
        if "maxLength" in s:
            negated_strings.append(JSONTypeString(
                {"minLength": s["maxLength"] + 1}))
        if "pattern" in s:
            # Explicitly anchor pattern when assigned to the json key
            # to reflect the greenery lib behavior on the json object.
            patrn = utils.prepare_pattern_for_greenry(
                utils.regex_unanchor(s["pattern"]))
            negated_strings.append(JSONTypeString(
                {"pattern": "^" + utils.complement_of_string_pattern(patrn) + "$"}))

        if len(negated_strings) == 0:
            return non_string
        else:
            joined_string = boolToConstructor.get(
                "anyOf")({"anyOf": negated_strings})
            return non_string.join(joined_string)


class JSONTypeNumeric(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.minimum = self.get("minimum", -I.inf)
        self.maximum = self.get("maximum", I.inf)
        self.exclusiveMinimum = self.get("exclusiveMinimum", False)
        self.exclusiveMaximum = self.get("exclusiveMaximum", False)
        self.multipleOf = self.get("multipleOf", None)

    def _isUninhabited(self):
        return self.interval.empty \
            or utils.is_num(self.multipleOf) and self.multipleOf > self.maximum

    def updateInternalState(self):
        pass

    def _meet(self, s):

        pass

    def _join(self, s):
        # join integer with number
        return JSONanyOf({"anyOf": [self, s]})


class JSONTypeInteger(JSONTypeNumeric):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "integer"

    def build_interval_draft4(self):
        # min, max, and interval attributes handle
        # exclusive min/max as well as float values
        # of min/max.
        # All type operations such as meet, join,
        # and subtype should rely only on interval
        # and min/max attributes.

        pass

    def _join(self, s):

        def _joinInteger(s1, s2):
            print_db("Trying to joinInteger")
            if s2.type == "integer":
                ret = {}
                if utils.are_intervals_mergable(s1.interval, s2.interval):
                    if not s1.multipleOf and not s2.multipleOf:
                        joined_interval = s1.interval | s2.interval
                        if utils.is_num(joined_interval.lower):
                            ret["minimum"] = joined_interval.lower
                        if utils.is_num(joined_interval.upper):
                            ret["maximum"] = joined_interval.upper
                        return JSONTypeInteger(ret)
                    elif (s1.multipleOf and utils.is_interval_finite(s1.interval)) or \
                            (s2.multipleOf and utils.is_interval_finite(s2.interval)):
                        ret = JSONanyOf({"anyOf": [s1, s2]})
                        ret.nonTrivialJoin = True
                        return ret
            # elif s2.type == "anyOf":
            #     import copy
            #     ret = copy.deepcopy(self)
            #     for i in s2.anyOf:
            #         ret = ret.join(i)
            #     return ret

            print_db("NonTrivial is not set")
            return JSONanyOf({"anyOf": [s1, s2]})

        return _joinInteger(self, s)

    def _isSubtype(self, s):

        def _isIntegerSubtype(s1, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isIntegerSubtype)

    def _isSubtype_nonTrivial(self, s):
        print_db("Nontrivial Integer subtype")
        if s.type == "anyOf":
            intervals = []
            interval_to_mulofs = {}
            for num_schema in s.anyOf:
                if num_schema.interval not in interval_to_mulofs:
                    interval_to_mulofs[num_schema.interval] = [
                        num_schema.multipleOf] if num_schema.multipleOf else []
                elif num_schema.multipleOf:
                    interval_to_mulofs[num_schema.interval].append(
                        num_schema.multipleOf)

                added = False
                for j in list(intervals):
                    if utils.are_intervals_mergable(num_schema.interval, j):
                        intervals.remove(j)
                        intervals.append((num_schema.interval | j).enclosure)
                        added = True
                if not added:
                    intervals.append(num_schema.interval)

            mulof = [self.multipleOf] if self.multipleOf else []
            for x in utils.generate_range_with_multipleof(range(self.minimum, self.maximum+1), mulof, []):
                for interv, m in interval_to_mulofs.items():
                    if x in interv:
                        if m:
                            if any(x % i == 0 for i in m if i != None):
                                break
                        else:
                            break
                else:
                    return False

            return True

    @staticmethod
    def neg(s):
        negated_ints = []
        non_ints = boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("number", "integer")})

        if "minimum" in s:
            # if "exclusiveMinimum":
            negated_ints.append(JSONTypeInteger({"maximum": s["minimum"] - 1}))
            # else:
            #     negated_numbers.append(JSONTypeNumber(
            #         {"maximum": s["minimum"], "exclusiveMaximum": True}))
        if "maximum" in s:
            # if "exclusiveMaximum":
            negated_ints.append(JSONTypeInteger({"minimum": s["maximum"] + 1}))
            # else:
            #     negated_numbers.append(JSONTypeNumber(
            #         {"minimum": s["maximum"], "exclusiveMinimum": True}))
        # TODO: No handling of multipleOf at the moment.

        if len(negated_ints) == 0:
            return non_ints
        else:
            joined_ints = boolToConstructor.get(
                "anyOf")({"anyOf": negated_ints})
            return non_ints.join(joined_ints)


class JSONTypeNumber(JSONTypeNumeric):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "number"

    def build_interval_draft4(self):
        pass

    def _join(self, s):

        def _joinNumber(s1, s2):
            if s2.type in definitions.Jnumeric:
                ret = {}
                if s1.interval.overlaps(s2.interval):
                    joined_interval = s1.interval | s2.interval
                    if utils.is_num(joined_interval.lower):
                        ret["minimum"] = joined_interval.lower
                        if not joined_interval.left:
                            ret["exclusiveMinimum"] = True
                    if utils.is_num(joined_interval.upper):
                        ret["maximum"] = joined_interval.upper
                        if not joined_interval.right:
                            ret["exclusiveMaximum"] = True
                    gcd = utils.gcd(s1.multipleOf, s2.multipleOf)
                    if utils.is_num(gcd) and gcd != 1:
                        ret["multipleOf"] = gcd
                else:
                    return JSONanyOf({"anyOf": [s1, s2]})

                if s2.type == "integer":
                    ret = JSONTypeInteger(ret)
                    return JSONanyOf({"anyOf": [s1, ret]})
                else:
                    return JSONTypeNumber(ret)
            else:
                return JSONanyOf({"anyOf": [s1, s2]})

        return _joinNumber(self, s)

    def _isSubtype(self, s):

        def _isNumberSubtype(s1, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isNumberSubtype)

    @staticmethod
    def neg(s):
        negated_numbers = []
        non_numbers = boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("number", "integer")})

        if "minimum" in s:
            if "exclusiveMinimum":
                negated_numbers.append(
                    JSONTypeNumber({"maximum": s["minimum"]}))
            else:
                negated_numbers.append(JSONTypeNumber(
                    {"maximum": s["minimum"], "exclusiveMaximum": True}))
        if "maximum" in s:
            if "exclusiveMaximum":
                negated_numbers.append(
                    JSONTypeNumber({"minimum": s["maximum"]}))
            else:
                negated_numbers.append(JSONTypeNumber(
                    {"minimum": s["maximum"], "exclusiveMinimum": True}))
        # TODO: No handling of multipleOf at the moment.

        if len(negated_numbers) == 0:
            return non_numbers
        else:
            joined_numbers = boolToConstructor.get(
                "anyOf")({"anyOf": negated_numbers})
            return non_numbers.join(joined_numbers)


class JSONTypeBoolean(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "boolean"
        # _enum = self.get("enum")
        # if _enum and len(_enum) == 2:
        #     del self[_enum]

    def _isUninhabited(self):
        return False

    def _meet(self, s):

        pass

    def _isSubtype(self, s):

        def _isBooleanSubtype(self, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isBooleanSubtype)

    @staticmethod
    def neg(s):
        negated_boolean = []
        non_boolean = boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("boolean")})
        
        # booleans are allowed to keep enums, so check if any
        _enum = s.get("enum")
        if _enum:
            if len(_enum) == 1: # exactly negating one value, return the other
                # negated_boolean.append(JSONTypeBoolean({"enum": [not _enum[0]]}))
                return non_boolean.join(JSONTypeBoolean({"enum": [not _enum[0]]}))
        
        return non_boolean


class JSONTypeNull(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "null"

    def _isUninhabited(self):
        return False

    def _meet(self, s):

        pass

    def _isSubtype(self, s):

        def _isNullSubtype(self, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isNullSubtype)

    @staticmethod
    def neg(s):
        return boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("null")})


class JSONTypeArray(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "array"
        self.minItems = self.get("minItems", 0)
        self.maxItems = self.get("maxItems", I.inf)
        self.items_ = self.get("items", JSONtop())
        self.additionalItems = self.get("additionalItems", True)
        self.uniqueItems = self.get("uniqueItems", False)

    def compute_actual_maxItems(self):
        pass

    def _isUninhabited(self):
        return (self.minItems > self.maxItems) or \
            (utils.is_list(self.items_) and self.additionalItems ==
             False and self.minItems > len(self.items_)) or \
            (utils.is_list(self.items_) and len(self.items_) == 0)

    def updateInternalState(self):
        pass

    def _meet(self, s):

        pass

    def _isSubtype(self, s):

        def _isArraySubtype(s1, s2):
            pass

        return super().isSubtype_handle_rhs(s, _isArraySubtype)

    @staticmethod
    def neg(s):
        # for k, default in JSONTypeArray.kw_defaults.items():
        #     if s.__getattr__(k) != default:
        #         break
        # else:
        if s.keys() & definitions.JtypesToKeywords['array']:
            raise UnsupportedNegatedArray(schema=s)
        else: 
             return boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("array")})


class JSONTypeObject(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = self["type"] = "object"
        self.properties = self.get("properties", {})
        self.additionalProperties = self.get("additionalProperties", JSONtop())
        self.required = self.get("required", [])
        self.minProperties = self.get("minProperties", 0)
        self.maxProperties = self.get("maxProperties", I.inf)
        self.patternProperties = {}
        if "patternProperties" in self:
            for k, v in self["patternProperties"].items():
                self.patternProperties[utils.regex_unanchor(k)] = v

    def compute_actual_min_max_Properties(self):

        pass

        # if is_bot(self.additionalProperties): # This is wrong because of patternProperties
        #     new_max = min(self.maxProperties, len(self.properties))
        #     if new_max != self.maxProperties:
        #         self.maxProperties = new_max

    def _isUninhabited(self):

        def required_is_uninhabited(s):
            ''' checks if every required key is actually allowed 
                by the key restrictions '''
            if s.additionalProperties:
                return False

            for k in s.required:
                if not k in s.properties.keys():
                    for k_ in s.patternProperties.keys():
                        if utils.regex_matches_string(k_, k):
                            break
                    else:
                        # here, inner loop finished and key was not found;
                        # so it is uninhabited because a required key is not allowed
                        return True

            return False

        return self.minProperties > self.maxProperties \
            or len(self.required) > self.maxProperties \
            or required_is_uninhabited(self)

    def updateInternalState(self):
        pass
        #
        # if self.patternProperties != self.kw_defaults["patternProperties"]:
        #     p = {}
        #     for k in list(self.patternProperties.keys()):
        #         v = self.patternProperties.pop(k)
        #         new_k = utils.regex_unanchor(k)
        #         p[new_k] = v
        #     for k in p.keys():
        #         self.patternProperties[k] = p[k]

    def _meet(self, s):

        pass

    def _isSubtype(self, s):

        def _isObjectSubtype(s1, s2):
            ''' The general intuition is that a json object with more keys is more restrictive 
                than a similar object with fewer keys. 

                E.g.: if corresponding keys have same schemas, then 
                {name: {..}, age: {..}} <: {name: {..}}
                {name: {..}, age: {..}} />: {name: {..}}

                So the subtype checking is divided into two major parts:
                I) lhs keys/patterns/additional should be a superset of rhs
                II) schemas of comparable keys should have lhs <: rhs
            '''
            pass

        return super().isSubtype_handle_rhs(s, _isObjectSubtype)

    @staticmethod
    def neg(s):
        # for k, default in JSONTypeObject.kw_defaults.items():
        #     if s.__getattr__(k) != default:
        #         break
        # else:
        if s.keys() & definitions.JtypesToKeywords['object']:
            raise UnsupportedNegatedObject(schema=s)
        else: 
             return boolToConstructor.get("anyOf")(
            {"anyOf": get_default_types_except("object")})



def JSONanyOfFactory(s):
    ret = JSONbot()
    for i in s.get("anyOf"):
        ret = ret.join(i)

    return ret


class JSONanyOf(JSONschema):

    def __init__(self, s):
        super().__init__(s)
        self.type = "anyOf"
        self.anyOf = self.get("anyOf")
        self.nonTrivialJoin = False

    # def __eq__(self, other):
    #     ''' This is some sort of hack to compare two anyOf schemas for equality
    #         instead performing the proper subtype checks. It works for simple cases
    #         where the schemas in anyOf are dicts with no nested lists/dicts... .
    #         I think this should be avoided and should not be needed once we are done
    #         with all cases of join. '''
    #     if isinstance(other, JSONanyOf):
    #         return set(tuple(sorted(d.items())) for d in self.anyOf) == set(tuple(sorted(d.items())) for d in other.anyOf)
    #     else:
    #         return super().__eq__(other)

    def updateInternalState(self):
        pass

    def _isUninhabited(self):
        return all(is_bot(i) for i in self.anyOf)

    def _meet(self, s):

        pass

    @staticmethod
    def _meetAnyOf(s1, s2):
        pass

    def _join(self, s):
        ret = []
        if s.type == "anyOf":
            return JSONanyOfFactory({"anyOf": self.anyOf + s.anyOf})
        else:
            for i in self.anyOf:
                if i.type == s.type:
                    t = i.join(s)
                    if t.type != "anyOf":
                        # successful join, add new result and terminate
                        self.anyOf.remove(i)
                        self.anyOf.append(t)
                        break
            else:
                # loop exited normally without breaking
                # so add the single schema manually
                self.anyOf.append(s)
            return self

    def _isSubtype(self, s):

        def _isAnyofSubtype(s1, s2):
            for s in s1.anyOf:
                if not s.isSubtype(s2):
                    print_db("RHS in anyOf subtype", s2)
                    return False
            return True

        return _isAnyofSubtype(self, s)


def JSONallOfFactory(s):
    pass


# def JSONnotFactory(s):
#     t = s.type
#     if t in definitions.Jtypes:
#         anyofs = []
#         for t_i in definitions.Jtypes - set([t]):
#             anyofs.append(typeToConstructor.get(t_i)({"type": t_i}))
#         anyofs.append(negTypeToConstructor.get(t)(s))
#         return boolToConstructor.get("anyOf")({"anyOf": anyofs})
    # return JSONanyOf({"anyOf": anyofs})


typeToConstructor = {
    "string": JSONTypeString,
    "integer": JSONTypeInteger,
    "number": JSONTypeNumber,
    "boolean": JSONTypeBoolean,
    "null": JSONTypeNull,
    "array": JSONTypeArray,
    "object": JSONTypeObject
}

boolToConstructor = {
    "anyOf": JSONanyOfFactory,
    "allOf": JSONallOfFactory
}


def get_default_types_except(*args):
    ret = []
    for t in sorted(set(typeToConstructor.keys()).difference(args)):
        ret.append(typeToConstructor[t]({}))
    return ret
